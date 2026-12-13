import os
import tempfile
import sqlite3
import unittest
from db_manager import DatabaseManager
from transaction_service import TransactionService
from case_generator import CaseGenerator
from intent_classifier import IntentClassifier
from entity_extractor import extract_entities

class TestCardDisputeAssistant(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.db = DatabaseManager(os.path.join(self.tmp.name, "test.db"))
        self.db.initialize()

    def tearDown(self):
        self.tmp.cleanup()

    def test_intent_dispute(self):
        self.assertEqual(IntentClassifier().predict("I want to dispute a payment"), "dispute")

    def test_case_details_intent(self):
        self.assertEqual(IntentClassifier().predict("give details of DSP000001"), "case_details")

    def test_intent_unauthorized(self):
        self.assertEqual(IntentClassifier().predict("I did not make this payment"), "unauthorized")

    def test_extract_transaction_id(self):
        self.assertEqual(extract_entities("Please check txn1001")["transaction_id"], "TXN1001")

    def test_extract_amount(self):
        self.assertEqual(extract_entities("I was charged ₹2,499")["amount"], 2499.0)

    def test_transaction_lookup(self):
        txn = TransactionService(self.db).find_by_id("TXN1001")
        self.assertEqual(txn["merchant"], "Northstar Store")

    def test_invalid_transaction(self):
        self.assertIsNone(TransactionService(self.db).find_by_id("TXN9999"))

    def test_case_creation(self):
        txn = TransactionService(self.db).find_by_id("TXN1001")
        case = CaseGenerator(self.db).create_case(txn, "unauthorized")
        self.assertTrue(case["case_id"].startswith("DSP"))
        self.assertEqual(case["status"], "Submitted for review")

    def test_duplicate_case_rejected(self):
        txn = TransactionService(self.db).find_by_id("TXN1001")
        CaseGenerator(self.db).create_case(txn, "unauthorized")
        with self.assertRaises(ValueError):
            CaseGenerator(self.db).create_case(txn, "duplicate")


    def test_cancel_word_in_question_is_not_cancel_command(self):
        classifier = IntentClassifier()
        self.assertEqual(
            classifier.predict("Shall I close or cancel duplicate case for TXN1001?"),
            "case_cancel_question"
        )

    def test_explicit_cancel_command_is_cancel(self):
        classifier = IntentClassifier()
        self.assertEqual(classifier.predict("cancel this conversation"), "cancel")

    def test_get_case_by_transaction(self):
        txn = TransactionService(self.db).find_by_id("TXN1001")
        created = CaseGenerator(self.db).create_case(txn, "duplicate")
        existing = self.db.get_case_by_transaction("TXN1001")
        self.assertEqual(existing["case_id"], created["case_id"])


    def test_duplicate_case_question_intent(self):
        self.assertEqual(
            IntentClassifier().predict("Shall I create another case for same transaction"),
            "duplicate_case_question"
        )

    def test_dispute_category_help_intent(self):
        self.assertEqual(
            IntentClassifier().predict("provide the dispute category"),
            "dispute_category_help"
        )

    def test_transaction_id_help_intent(self):
        self.assertEqual(
            IntentClassifier().predict("what is transaction ID?"),
            "transaction_id_help"
        )


    def test_add_second_category_same_case_id(self):
        txn = TransactionService(self.db).find_by_id("TXN1001")
        created = CaseGenerator(self.db).create_case(txn, "unauthorized", "not my payment")
        result = self.db.add_dispute_category(created["case_id"], "duplicate", "charged twice")
        self.assertTrue(result["added"])
        case = self.db.get_case(created["case_id"])
        self.assertEqual(case["case_id"], created["case_id"])
        self.assertEqual([x["category"] for x in case["categories"]], ["unauthorized", "duplicate"])
        self.assertEqual(case["status"], "Submitted for review")

    def test_same_category_not_added_twice(self):
        txn = TransactionService(self.db).find_by_id("TXN1001")
        created = CaseGenerator(self.db).create_case(txn, "unauthorized")
        first = self.db.add_dispute_category(created["case_id"], "duplicate")
        second = self.db.add_dispute_category(created["case_id"], "duplicate")
        self.assertTrue(first["added"])
        self.assertTrue(second["duplicate"])

    def test_existing_case_reason_migrated_to_categories(self):
        txn = TransactionService(self.db).find_by_id("TXN1001")
        created = CaseGenerator(self.db).create_case(txn, "wrong_amount")
        categories = self.db.get_case_categories(created["case_id"])
        self.assertEqual([x["category"] for x in categories], ["wrong_amount"])



    def test_another_transaction_question_intent(self):
        self.assertEqual(
            IntentClassifier().predict("whether I can raise dispute for another transaction id"),
            "new_transaction_question"
        )

    def test_selected_transaction_question_intent(self):
        self.assertEqual(
            IntentClassifier().predict("which transaction id is selected?"),
            "selected_transaction_question"
        )



    def test_existing_dispute_detected_even_if_legacy_flag_is_false(self):
        txn = TransactionService(self.db).find_by_id("TXN1002")
        created = CaseGenerator(self.db).create_case(txn, "goods_not_received")
        with self.db._connect() as conn:
            conn.execute("UPDATE transactions SET disputed = 0 WHERE transaction_id = 'TXN1002'")
        refreshed = TransactionService(self.db).find_by_id("TXN1002")
        self.assertTrue(refreshed["disputed"])
        self.assertEqual(
            self.db.get_case_by_transaction("TXN1002")["case_id"],
            created["case_id"]
        )

    def test_create_dispute_checks_existing_case_record(self):
        txn = TransactionService(self.db).find_by_id("TXN1002")
        created = CaseGenerator(self.db).create_case(txn, "goods_not_received")
        with self.db._connect() as conn:
            conn.execute("UPDATE transactions SET disputed = 0 WHERE transaction_id = 'TXN1002'")
        with self.assertRaisesRegex(ValueError, created["case_id"]):
            CaseGenerator(self.db).create_case(txn, "duplicate")



    def test_refund_not_received_is_not_goods_not_received(self):
        from slot_filler import SlotFiller
        filler = SlotFiller()
        self.assertEqual(filler.extract_reason("Refund not received"), "refund_not_received")
        self.assertEqual(filler.extract_reason("refund has not arrived"), "refund_not_received")

    def test_goods_services_not_received_remains_correct(self):
        from slot_filler import SlotFiller
        filler = SlotFiller()
        self.assertEqual(
            filler.extract_reason("Goods/services not received"),
            "goods_not_received"
        )
        self.assertEqual(filler.extract_reason("Service not received"), "goods_not_received")



    def test_duplicate_category_keeps_add_category_flow_active(self):
        import tempfile
        from app_controller import AppController

        with tempfile.TemporaryDirectory() as td:
            app = AppController(os.path.join(td, "dialogue.db"))
            sid = "duplicate-category-follow-up"
            app.process_message("TXN1002", sid)
            app.process_message("wrong amount", sid)
            created_message = app.process_message("confirm", sid)
            self.assertIn("created successfully", created_message.lower())

            app.process_message("add another category", sid)
            duplicate_reply = app.process_message("wrong amount", sid)
            self.assertIn("already included", duplicate_reply.lower())

            add_reply = app.process_message("refund not received", sid)
            self.assertIn("refund not received", add_reply.lower())
            self.assertIn("has been added", add_reply.lower())

            case = app.db.get_case_by_transaction("TXN1002")
            self.assertEqual(
                [item["category"] for item in case["categories"]],
                ["wrong_amount", "refund_not_received"]
            )
            self.assertEqual(case["case_id"], "DSP000001")



    def test_switch_transaction_after_duplicate_category_prompt(self):
        import tempfile
        from app_controller import AppController

        with tempfile.TemporaryDirectory() as td:
            app = AppController(os.path.join(td, "switch.db"))
            sid = "switch-after-duplicate"
            app.process_message("TXN1002", sid)
            app.process_message("wrong amount", sid)
            app.process_message("confirm", sid)
            app.process_message("add another category", sid)
            duplicate = app.process_message("wrong amount", sid)
            self.assertIn("already included", duplicate.lower())

            switched = app.process_message("TXN1003", sid)
            self.assertIn("TXN1003", switched)
            self.assertIn("different transaction", switched.lower())
            self.assertIn("DSP000001", switched)
            ctx = app.dialogue.context.get(sid)
            self.assertEqual(ctx["transaction"]["transaction_id"], "TXN1003")
            self.assertEqual(ctx["pending"], "reason")

            first_case = app.db.get_case_by_transaction("TXN1002")
            self.assertEqual(first_case["case_id"], "DSP000001")
            self.assertEqual(
                [item["category"] for item in first_case["categories"]],
                ["wrong_amount"]
            )

    def test_switch_to_already_disputed_transaction_during_add_category(self):
        import tempfile
        from app_controller import AppController

        with tempfile.TemporaryDirectory() as td:
            app = AppController(os.path.join(td, "switch_existing.db"))
            sid = "switch-to-existing"
            app.process_message("TXN1002", sid)
            app.process_message("wrong amount", sid)
            app.process_message("confirm", sid)

            app.process_message("TXN1003", sid)
            app.process_message("duplicate charge", sid)
            app.process_message("confirm", sid)

            app.process_message("add another category", sid)
            app.process_message("wrong amount", sid)
            response = app.process_message("TXN1002", sid)
            self.assertIn("already has mock dispute case", response.lower())
            self.assertIn("DSP000001", response)



    def test_category_selected_directly_after_submitted_case_and_category_help(self):
        from app_controller import AppController

        sid = "post-submit-category-direct"
        app = AppController(self.db.db_path)
        app.process_message("TXN1001", sid)
        app.process_message("wrong amount", sid)
        app.process_message("confirm", sid)

        help_reply = app.process_message("provide the dispute category", sid)
        self.assertIn("Refund not received", help_reply)

        duplicate_reply = app.process_message("Wrong amount", sid)
        self.assertIn("already included", duplicate_reply.lower())

        add_reply = app.process_message("Refund not received", sid)
        self.assertIn("has been added", add_reply.lower())
        case = self.db.get_case_by_transaction("TXN1001")
        self.assertEqual(case["case_id"], "DSP000001")
        self.assertEqual(
            [item["category"] for item in case["categories"]],
            ["wrong_amount", "refund_not_received"]
        )
        self.assertEqual(case["status"], "Submitted for review")

    def test_category_added_directly_after_submission_without_help_prompt(self):
        from app_controller import AppController

        sid = "post-submit-category-direct-2"
        app = AppController(self.db.db_path)
        app.process_message("TXN1001", sid)
        app.process_message("wrong amount", sid)
        app.process_message("confirm", sid)

        reply = app.process_message("Refund not received", sid)
        self.assertIn("has been added", reply.lower())
        case = self.db.get_case_by_transaction("TXN1001")
        self.assertEqual(
            [item["category"] for item in case["categories"]],
            ["wrong_amount", "refund_not_received"]
        )



    def test_display_other_category_during_add_category_flow(self):
        from app_controller import AppController

        sid = "display-other-category"
        app = AppController(self.db.db_path)
        app.process_message("TXN1001", sid)
        app.process_message("wrong amount", sid)
        app.process_message("confirm", sid)
        app.process_message("add another category", sid)

        duplicate = app.process_message("wrong amount", sid)
        self.assertIn("already included", duplicate.lower())

        help_reply = app.process_message("display other category", sid)
        self.assertIn("Refund not received", help_reply)
        self.assertIn("Duplicate charge", help_reply)
        self.assertNotIn("- Wrong amount", help_reply)

        add_reply = app.process_message("Refund not received", sid)
        self.assertIn("has been added", add_reply.lower())
        case = self.db.get_case_by_transaction("TXN1001")
        self.assertEqual(
            [item["category"] for item in case["categories"]],
            ["wrong_amount", "refund_not_received"]
        )

    def test_display_list_of_category_intent(self):
        self.assertEqual(
            IntentClassifier().predict("display list of category"),
            "dispute_category_help"
        )



    def test_database_connection_is_closed_after_context(self):
        with self.db._connect() as conn:
            conn.execute("SELECT 1").fetchone()
        with self.assertRaises(sqlite3.ProgrammingError):
            conn.execute("SELECT 1")

    def test_category_prompt_uses_real_line_breaks_and_excludes_added_categories(self):
        from app_controller import AppController

        sid = "category-prompt-format"
        app = AppController(self.db.db_path)
        app.process_message("TXN1001", sid)
        app.process_message("wrong amount", sid)
        app.process_message("confirm", sid)
        reply = app.process_message("add another category", sid)

        self.assertIn("\nCurrent categories:", reply)
        self.assertNotIn(r"\nCurrent categories:", reply)
        self.assertNotIn("- Wrong amount", reply)
        self.assertIn("- Refund not received", reply)


if __name__ == "__main__":
    unittest.main()

class TestAuditTrail(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.db = DatabaseManager(os.path.join(self.tmp.name, "audit.db"))
        self.db.initialize()

    def tearDown(self):
        self.tmp.cleanup()

    def test_transaction_lookup_is_audited(self):
        self.db.get_transaction("TXN1001")
        logs = self.db.get_audit_logs(event_type="transaction_lookup")
        self.assertEqual(logs[0]["outcome"], "SUCCESS")
        self.assertEqual(logs[0]["transaction_id"], "TXN1001")

    def test_transaction_lookup_includes_existing_case_id(self):
        case = self.db.create_dispute("TXN1001", "duplicate")
        self.db.get_transaction("TXN1001")
        logs = self.db.get_audit_logs(event_type="transaction_lookup")
        self.assertEqual(logs[0]["transaction_id"], "TXN1001")
        self.assertEqual(logs[0]["case_id"], case["case_id"])

    def test_case_creation_and_category_addition_are_audited(self):
        txn = self.db.get_transaction("TXN1001")
        case = self.db.create_dispute("TXN1001", "unauthorized")
        self.db.add_dispute_category(case["case_id"], "duplicate")
        logs = self.db.get_audit_logs(case_id=case["case_id"])
        self.assertEqual({row["event_type"] for row in logs},
                         {"dispute_creation", "category_addition"})

    def test_category_addition_audit_includes_transaction_id(self):
        case = self.db.create_dispute("TXN1002", "unauthorized")
        self.db.add_dispute_category(case["case_id"], "duplicate")

        logs = self.db.get_audit_logs(
            case_id=case["case_id"], event_type="category_addition"
        )
        self.assertEqual(len(logs), 1)
        self.assertEqual(logs[0]["transaction_id"], "TXN1002")
        self.assertEqual(logs[0]["case_id"], case["case_id"])

    def test_audit_filters_work(self):
        self.db.log_event("sample_event", "SUCCESS", transaction_id="TXN1001")
        self.db.log_event("sample_event", "FAILED", transaction_id="TXN1002")
        rows = self.db.get_audit_logs(transaction_id="txn1001", outcome="SUCCESS")
        self.assertEqual(len(rows), 1)
        self.assertEqual(rows[0]["transaction_id"], "TXN1001")

    def test_duplicate_dispute_attempt_is_audited(self):
        self.db.create_dispute("TXN1001", "unauthorized")
        with self.assertRaises(ValueError):
            self.db.create_dispute("TXN1001", "duplicate")
        rows = self.db.get_audit_logs(event_type="dispute_creation", outcome="REJECTED")
        self.assertEqual(len(rows), 1)

class TestAuditSessionPropagation(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.db_path = os.path.join(self.tmp.name, "session_audit.db")

    def tearDown(self):
        self.tmp.cleanup()

    def test_all_workflow_audit_events_include_browser_session_id(self):
        from app_controller import AppController

        session_id = "browser-session-test-001"
        app = AppController(self.db_path)
        app.process_message("TXN1001", session_id)
        app.process_message("wrong amount", session_id)
        app.process_message("confirm", session_id)
        app.process_message("add another category", session_id)
        app.process_message("refund not received", session_id)

        rows = app.db.get_audit_logs(limit=200)
        event_types = {row["event_type"] for row in rows}
        self.assertTrue({"transaction_lookup", "dispute_creation", "category_addition"}.issubset(event_types))
        self.assertTrue(rows)
        self.assertTrue(all(row["session_id"] == session_id for row in rows))

    def test_chat_turn_processed_includes_active_case_id(self):
        from app_controller import AppController

        session_id = "case-linked-session"
        app = AppController(self.db_path)
        app.process_message("TXN1001", session_id)
        app.process_message("wrong amount", session_id)
        app.process_message("confirm", session_id)
        app.process_message("what is my case status?", session_id)

        rows = app.db.get_audit_logs(event_type="chat_turn_processed", limit=50)
        linked_rows = [row for row in rows if row["case_id"]]
        self.assertTrue(linked_rows)
        self.assertTrue(all(row["transaction_id"] == "TXN1001" for row in linked_rows))
        self.assertTrue(all(row["case_id"] == "DSP000001" for row in linked_rows))

    def test_switch_to_undisputed_transaction_does_not_reuse_previous_case_id(self):
        from app_controller import AppController

        session_id = "case-switch-audit-session"
        app = AppController(self.db_path)
        app.process_message("TXN1001", session_id)
        app.process_message("duplicate charge", session_id)
        app.process_message("confirm", session_id)

        # Switch to a different transaction that has no dispute case.
        response = app.process_message("TXN1003", session_id)
        self.assertIn("TXN1003", response)
        ctx = app.dialogue.context.get(session_id)
        self.assertEqual(ctx["transaction"]["transaction_id"], "TXN1003")
        self.assertIsNone(ctx.get("target_case_id"))
        # Keep the prior case available as historical context only.
        self.assertEqual(ctx.get("last_case"), "DSP000001")

        rows = app.db.get_audit_logs(event_type="chat_turn_processed", limit=50)
        switched_turn = next(
            row for row in rows
            if row["transaction_id"] == "TXN1003"
        )
        self.assertIsNone(switched_turn["case_id"])

    def test_switch_to_transaction_with_its_own_case_uses_that_case_id(self):
        from app_controller import AppController

        session_id = "case-switch-existing-audit-session"
        app = AppController(self.db_path)
        app.process_message("TXN1001", session_id)
        app.process_message("duplicate charge", session_id)
        app.process_message("confirm", session_id)
        app.process_message("TXN1002", session_id)
        app.process_message("wrong amount", session_id)
        app.process_message("confirm", session_id)

        rows = app.db.get_audit_logs(event_type="chat_turn_processed", limit=100)
        txn2_rows = [row for row in rows if row["transaction_id"] == "TXN1002"]
        self.assertTrue(txn2_rows)
        self.assertTrue(all(row["case_id"] == "DSP000002" for row in txn2_rows if row["case_id"]))
        self.assertNotIn("DSP000001", [row["case_id"] for row in txn2_rows])

    def test_session_id_is_stable_per_session_and_unique_across_sessions(self):
        from session_utils import ensure_session_id

        browser_a = {}
        browser_b = {}
        first_id = ensure_session_id(browser_a)
        rerun_id = ensure_session_id(browser_a)
        second_id = ensure_session_id(browser_b)

        self.assertEqual(first_id, rerun_id)
        self.assertNotEqual(first_id, second_id)
        self.assertEqual(len(first_id), 36)
        self.assertEqual(len(second_id), 36)

class TestCaseCancellationAndClosure(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        from app_controller import AppController
        self.app = AppController(os.path.join(self.tmp.name, "case_actions.db"))
        self.session_id = "case-action-test-session"
        self.app.process_message("TXN1001", self.session_id)
        self.app.process_message("duplicate charge", self.session_id)
        self.app.process_message("confirm", self.session_id)
        self.case = self.app.db.get_case_by_transaction("TXN1001")

    def tearDown(self):
        self.tmp.cleanup()

    def test_case_action_request_intent_detected(self):
        classifier = IntentClassifier()
        self.assertEqual(classifier.predict("cancel or close dispute case"), "case_action_request")
        self.assertEqual(classifier.predict("cancel dispute case DSP000001"), "case_action_request")
        self.assertEqual(classifier.predict("close the dispute case"), "case_action_request")
        self.assertEqual(classifier.predict("cancel this conversation"), "cancel")

    def test_cancel_or_close_requires_choice_then_confirmation(self):
        response = self.app.process_message("cancel or close dispute case", self.session_id)
        self.assertIn("cancel", response.lower())
        self.assertIn("close", response.lower())
        self.assertEqual(self.app.db.get_case(self.case["case_id"])["status"], "Submitted for review")

        response = self.app.process_message("cancel", self.session_id)
        self.assertIn("confirm", response.lower())
        self.assertEqual(self.app.db.get_case(self.case["case_id"])["status"], "Submitted for review")

        response = self.app.process_message("yes", self.session_id)
        self.assertIn("Cancelled", response)
        updated = self.app.db.get_case(self.case["case_id"])
        self.assertEqual(updated["status"], "Cancelled")
        self.assertEqual(updated["transaction_id"], "TXN1001")
        self.assertEqual([c["category"] for c in updated["categories"]], ["duplicate"])

    def test_close_case_requires_confirmation(self):
        response = self.app.process_message("close dispute case", self.session_id)
        self.assertIn("confirm", response.lower())
        self.assertEqual(self.app.db.get_case(self.case["case_id"])["status"], "Submitted for review")
        response = self.app.process_message("yes", self.session_id)
        self.assertIn("Closed", response)
        self.assertEqual(self.app.db.get_case(self.case["case_id"])["status"], "Closed")

    def test_declining_case_action_keeps_case_unchanged(self):
        self.app.process_message("cancel dispute case", self.session_id)
        response = self.app.process_message("no", self.session_id)
        self.assertIn("No changes made", response)
        self.assertEqual(self.app.db.get_case(self.case["case_id"])["status"], "Submitted for review")

    def test_case_status_change_is_audited(self):
        self.app.process_message("cancel dispute case", self.session_id)
        self.app.process_message("yes", self.session_id)
        logs = self.app.db.get_audit_logs(case_id=self.case["case_id"], event_type="case_status_update")
        self.assertEqual(len(logs), 1)
        self.assertEqual(logs[0]["transaction_id"], "TXN1001")
        self.assertEqual(logs[0]["outcome"], "SUCCESS")
        self.assertEqual(logs[0]["session_id"], self.session_id)

    def test_already_cancelled_case_is_not_changed_again(self):
        self.app.process_message("cancel dispute case", self.session_id)
        self.app.process_message("yes", self.session_id)
        response = self.app.process_message("close dispute case", self.session_id)
        self.assertIn("already", response.lower())
        self.assertEqual(self.app.db.get_case(self.case["case_id"])["status"], "Cancelled")
