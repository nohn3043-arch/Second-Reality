"""Local regressions for the system audit repairs."""

import base64
from concurrent.futures import ThreadPoolExecutor
import os
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import Mock, patch

from audit_engine import SecondPerspectiveAuditor
from system.agent_engine import MemoryIntegrityError
from system.api import WorldAPI, _Handler
from system.keys import build_genesis_proof, generate_user_keypair, sign_with_device
from system.ledger import EconomicReserve, HistoryLedger, Storage
from system.runtime import World


class SystemRegression(unittest.TestCase):
    def setUp(self):
        directory = self.enterContext(TemporaryDirectory())
        self.enterContext(patch.dict(os.environ, {"STORAGE": "sqlite"}))
        self.enterContext(patch("system.ledger._DEFAULT_DATA_DIR", directory))
        self.directory = directory

    def world(self, world_id="regression", **kwargs):
        world = World(world_id, **kwargs)
        self.addCleanup(world.close)
        return world

    @staticmethod
    def identity():
        keys = generate_user_keypair()
        proof = build_genesis_proof(keys["secret"], {"name": "audit fixture"})
        return keys, proof

    def test_registration_login_and_websocket_gate(self):
        world = self.world()
        api = WorldAPI(world)
        keys, proof = self.identity()
        status, registered = api.dispatch("POST", "/agent/spawn", {"genesis_proof": proof}, None)
        self.assertEqual(status, 201)
        soul = registered["soul_hash"]
        status, challenge = api.dispatch("POST", "/auth/challenge", {"soul_hash": soul}, None)
        self.assertEqual(status, 200)
        nonce = challenge["nonce"]
        signature = sign_with_device(keys["secret"], nonce.encode("utf-8"))
        body = {"soul_hash": soul, "nonce": nonce, "signature": base64.b64encode(signature).decode()}
        status, session = api.dispatch("POST", "/auth/issue", body, None)
        self.assertEqual(status, 200)
        token = f"Bearer {session['access_token']}"
        status, _ = api.dispatch("POST", "/economy/issue", {"owner_soul": soul, "amount": 5}, token)
        self.assertEqual(status, 503)

        handler = Mock()
        handler.api = api
        handler.headers = {
            "Upgrade": "websocket",
            "Sec-WebSocket-Version": "13",
            "Sec-WebSocket-Key": base64.b64encode(bytes(16)).decode(),
        }
        _Handler._ws_stream(handler)
        handler._respond.assert_called_once_with(401, {"error": "authentication required"})
        handler.send_response.assert_not_called()
        handler.headers["Authorization"] = token
        with patch("system.api.select.select", return_value=([handler.connection], [], [])):
            with patch("system.api._ws_read_frame", return_value={"type": "close"}):
                _Handler._ws_stream(handler)
        handler.send_response.assert_called_once_with(101, "Switching Protocols")

    def test_world_isolation_and_restart(self):
        with self.subTest("similar world IDs have distinct paths"):
            first = self.world("audit/test", genesis_seed=12345)
            second = self.world("audit_test")
            self.assertNotEqual(first.storage.data_dir, second.storage.data_dir)
            with self.assertRaisesRegex(ValueError, "different or mixed world"):
                World("another-world", data_dir=first.storage.data_dir)
        _, proof = self.identity()
        agent = first.spawn_agent(personality={"openness": 0.8}, genesis_proof=proof)
        self.assertTrue(first.move_agent(agent.soul_hash, [3, 2, 1]))
        first.tick()
        first_actions = list(agent.action_history)
        restarted = self.world("audit/test")
        self.assertEqual(restarted.genesis_seed, 12345)
        events = [event["event"] for _, event, _ in restarted.history.chain]
        self.assertEqual(events.count("genesis"), 1)
        self.assertEqual(events.count("genesis_commitment"), 1)
        self.assertEqual(restarted.temporal_substrate.global_clock, 1)
        self.assertEqual(restarted.position_of(agent.soul_hash), [3.0, 2.0, 1.0])
        self.assertEqual(restarted.npcs[agent.soul_hash].action_history, first_actions)
        self.assertEqual(restarted.tick()["tick"], 2)
        self.assertEqual(second.history.chain[-1][1]["event"], "genesis_commitment")

    def test_history_uses_one_database_head(self):
        first_store = Storage(self.directory)
        second_store = Storage(self.directory)
        self.addCleanup(first_store.close)
        self.addCleanup(second_store.close)
        first, second = HistoryLedger(first_store), HistoryLedger(second_store)

        def append_events(ledger, group):
            for index in range(10):
                ledger.append({"group": group, "index": index, "timestamp": index})

        with ThreadPoolExecutor(max_workers=2) as pool:
            futures = [pool.submit(append_events, ledger, i) for i, ledger in enumerate((first, second))]
            for future in futures:
                future.result()
        self.assertEqual(len(first.chain), 20)
        self.assertEqual(first.chain, second.chain)
        self.assertTrue(first.validate_chain())

    def test_tick_write_failure_leaves_world_at_last_committed_state(self):
        world = self.world()
        _, proof = self.identity()
        agent = world.spawn_agent(genesis_proof=proof)
        old_needs = dict(agent.needs)
        with patch.object(world.history, "append", side_effect=OSError("unavailable")):
            with self.assertRaises(OSError):
                world.tick()
        self.assertEqual(world.temporal_substrate.global_clock, 0)
        self.assertEqual(agent.action_history, [])
        self.assertEqual(agent.needs, old_needs)
        self.assertEqual(world.tick()["tick"], 1)

    def test_reserve_and_nonfinite_amounts(self):
        store = Storage(self.directory)
        self.addCleanup(store.close)
        reserve = EconomicReserve(storage=store)
        owner = "a" * 64
        self.assertFalse(reserve.issue_pegged("coin", 10, owner))
        for amount in (True, float("inf"), float("nan"), 10**500):
            self.assertFalse(reserve.issue_pegged("coin", amount, owner, 10))
        self.assertFalse(reserve.issue_pegged("coin", 10, owner, 9))
        self.assertTrue(reserve.issue_pegged("coin", 10, owner, 10))
        self.assertFalse(reserve.deposit_reserve("coin", float("inf")))
        self.assertTrue(reserve.redeem("coin", 1, owner))
        store.execute("UPDATE reserve SET reserve_amount=? WHERE asset_id=?", (8, "coin"))
        self.assertFalse(reserve.redeem("coin", 1, owner))
        self.assertFalse(reserve.proof_of_reserve_report()[0]["poR_ok"])

    def test_memory_inventory_and_empty_world_audits(self):
        world = self.world()
        auditor = SecondPerspectiveAuditor()
        for check in (auditor._audit_memory_integrity, auditor._audit_npc_autonomy,
                      auditor._audit_economic_law, auditor._audit_decentralization):
            with self.subTest(check=check.__name__):
                self.assertTrue(check(world)["verdict"].startswith("PENDING"))
        soul = "a" * 64
        memory = {"content": "entry"}
        seal = world.memory_vault.store_memory(soul, memory)
        self.assertTrue(world.memory_vault.guardian.verify_memory(memory, seal, soul))
        self.assertFalse(world.memory_vault.guardian.verify_memory(memory, seal))
        self.assertTrue(auditor._audit_memory_integrity(world)["verdict"].startswith("PASS"))
        world.storage.execute("DELETE FROM memories WHERE soul_hash=?", (soul,))
        self.assertFalse(world.memory_vault.verify_all(soul))
        with self.assertRaises(MemoryIntegrityError):
            world.memory_integrity.export_memory(soul)
        self.assertTrue(auditor._audit_memory_integrity(world)["verdict"].startswith("FAILED"))

    def test_governance_finalization_is_stable(self):
        keys = {node: generate_user_keypair() for node in ("a", "b", "c")}
        world = self.world(governance_keys={node: pair["pubkey"] for node, pair in keys.items()})
        network = world.consensus
        for node, pair in keys.items():
            signature = sign_with_device(pair["secret"], node.encode("utf-8"))
            self.assertTrue(network.register_node(node, signature, pair["pubkey"]))
        proposal = network.create_proposal({"type": "review"}, "a")
        self.assertTrue(proposal)
        self.assertFalse(network.vote(proposal, "node_000", True))
        for node in ("a", "b"):
            signature = sign_with_device(keys[node]["secret"], network.vote_message(proposal, node, True))
            self.assertTrue(network.vote(proposal, node, True, signature))
        self.assertEqual(network.close_proposal(proposal), "passed")
        signature = sign_with_device(keys["c"]["secret"], network.vote_message(proposal, "c", False))
        self.assertFalse(network.vote(proposal, "c", False, signature))
        self.assertEqual(network.close_proposal(proposal), "passed")
        self.assertEqual(len(network.governance_log()), 1)


if __name__ == "__main__":
    unittest.main()
