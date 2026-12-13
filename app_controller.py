from text_preprocessor import preprocess
from entity_extractor import extract_entities
from nlp_processor import NLPProcessor
from dialogue_manager import DialogueManager
from transaction_service import TransactionService
from dispute_service import DisputeService
from case_generator import CaseGenerator
from db_manager import DatabaseManager

class AppController:
    """Connects the user interface, NLP pipeline, dialogue manager and backend services."""
    def __init__(self, db_path="data/card_disputes.db"):
        self.db = DatabaseManager(db_path)
        self.db.initialize()
        self.transaction_service = TransactionService(self.db)
        self.dispute_service = DisputeService(self.db)
        self.case_generator = CaseGenerator(self.db)
        self.nlp = NLPProcessor()
        self.dialogue = DialogueManager(
            self.transaction_service, self.dispute_service, self.case_generator
        )

    def process_message(self, message, session_id="default"):
        # Propagate the browser-session identifier to all lower-level database
        # audit events (transaction lookup, case creation, category addition).
        self.db.current_session_id = session_id
        # Record that a turn was received without persisting the user's raw message.
        self.db.log_event("chat_message_received", session_id=session_id,
                          details="A user message was received")
        try:
            cleaned = preprocess(message)
            entities = extract_entities(cleaned)
            intent = self.nlp.classify(cleaned)
            answer = self.dialogue.handle_message(
                original_message=message,
                cleaned_message=cleaned,
                entities=entities,
                intent=intent,
                session_id=session_id,
            )
            # Attach the active case from dialogue context when one exists. A turn
            # before a case is created correctly remains unassociated with a case.
            ctx = self.dialogue.context.get(session_id)
            txn_id = ((entities or {}).get("transaction_id")
                      or (ctx.get("transaction") or {}).get("transaction_id"))
            # Only associate a chat turn with the active case for the currently
            # selected transaction. `last_case` is historical context and may
            # belong to a different transaction after a transaction switch.
            case_id = ctx.get("target_case_id")
            if case_id and txn_id:
                active_case = self.dispute_service.get_case(case_id)
                if not active_case or active_case.get("transaction_id") != txn_id:
                    case_id = None
            self.db.log_event("chat_turn_processed", "SUCCESS", transaction_id=txn_id,
                              case_id=case_id, session_id=session_id,
                              details=f"Intent: {intent}")
            return answer
        except Exception as exc:
            self.db.log_event("chat_turn_processed", "FAILED", session_id=session_id,
                              details=f"Processing error: {type(exc).__name__}")
            raise

    def reset(self, session_id="default"):
        self.dialogue.reset(session_id)
