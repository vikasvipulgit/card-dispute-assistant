# Card Dispute Intake Assistant – Project 20

A Phase I task-oriented conversational AI application built with Python, Streamlit and SQLite. It uses synthetic transaction data and creates mock dispute cases only.

## 1. Features
- Transaction lookup by transaction ID or merchant name
- Rule-based intent classification
- Text preprocessing and transaction-ID/amount entity extraction
- Dialogue management and multi-turn context
- Slot filling for dispute reasons
- Missing/invalid input handling and transaction correction
- Mock dispute case generation and case-status lookup
- SQLite persistence and automated tests
- Application event audit logging with a filterable Streamlit audit-trail tab and CSV export

## 2. Project structure and member ownership

| Member | Responsibility | Files |
|---|---|---|
| 1 | UI, application development and NLP preprocessing | `app.py`, `ui.py`, `app_controller.py`, `text_preprocessor.py`, `entity_extractor.py` |
| 2 | NLP and response generation | `chatbot.py` (future orchestration extension), `nlp_processor.py`, `intent_classifier.py`, `response_generator.py` |
| 3 | Dialogue management and context | `dialogue_manager.py`, `slot_filler.py`, `context_manager.py` |
| 4 | Transaction lookup and case generation | `transaction_service.py`, `dispute_service.py`, `case_generator.py`, `db_manager.py` |

Each member should commit their own files and be able to explain and execute their component. Keep commit history and video timestamps aligned with the contribution matrix.

## 3. Setup

Python 3.10 or later is recommended.

```bash
python -m venv .venv
source .venv/bin/activate       # macOS/Linux
# .venv\\Scripts\\activate      # Windows

pip install -r requirements.txt
```

## 4. Run

From the project root:

```bash
streamlit run app.py
```

The SQLite database is created automatically at `data/card_disputes.db` and seeded from `data/transactions.csv` on first run.

## 5. Sample conversation

```text
User: I want to dispute TXN1001
Assistant: Displays transaction details and asks for the dispute reason.

User: I did not make this payment
Assistant: Displays a dispute summary and asks the user to confirm.

User: confirm
Assistant: Creates a mock case, for example DSP000001.
```

Other useful tests:
- `I want to dispute a transaction` → asks for transaction ID or merchant.
- `Please dispute TXN9999` → reports that the transaction is not found.
- `I want to dispute Northstar Store` → finds the matching transaction.
- `I was charged twice` → identifies duplicate-charge reason.
- `check status` → retrieves the last generated case status in the same session.
- Provide another transaction ID during the conversation → replaces the selected transaction.

## 6. Tests

```bash
python -m unittest discover -s tests -v
```

At least seven functional/edge tests are included. Record actual test output and screenshots in the assignment report.

## 7. Evaluation suggestions

Report these measurable metrics:
- Transaction lookup accuracy = correct transaction matches / lookup attempts
- Intent classification accuracy = correct predicted intents / labelled test utterances
- Slot-filling accuracy = correctly extracted dispute reasons / reason inputs
- Task completion rate = successfully generated mock cases / valid dispute attempts
- Invalid-input handling rate = correctly handled invalid inputs / invalid-input tests

Create a small labelled test set and report the denominator and actual counts; do not claim results without running the tests.

## 8. Scope and limitations
- All transactions are synthetic.
- Intent and reason detection use transparent keyword rules, not a trained language model.
- Merchant lookup is a simple text match and may need clarification for ambiguous matches.
- Conversation state is in memory for the current Streamlit session; it is not a persistent customer profile.
- The application does not contact a bank, block a card, reverse a payment, or submit a real chargeback.
- The displayed transaction amount is read-only. A customer correction should identify the correct transaction, not modify the bank's transaction record.

## 9. Phase II extension ideas
- Train and evaluate an ML intent classifier.
- Add retrieval-augmented generation over a synthetic/sample dispute policy.
- Add richer clarification for multiple merchant matches.
- Add evaluation datasets, dialogue quality metrics, logging, privacy controls and deployment documentation.

## 10. Academic integrity and reproducibility
Document library versions, test workloads, model identifiers (if added), and actual results. Disclose meaningful AI assistance as required by the assignment. Do not include real card numbers, credentials, or personally identifiable information.


## 11. Cancellation and duplicate-case handling
- A question such as "Shall I close or cancel duplicate case for TXN1001?" is treated as a question, not as a reset command.
- Only explicit commands such as "cancel this conversation", "never mind", or "start over" clear the in-memory dialogue.
- Clearing the conversation does not delete an already-created mock case from SQLite.
- If a transaction already has a case, the assistant returns the existing case ID and status instead of treating it as a new request.
- The demo does not implement closing/cancelling submitted cases.


## 12. Multiple dispute categories for one transaction
- A transaction can have one mock dispute case with multiple categories.
- When a user selects a transaction that already has a case, the assistant offers to add another category or view the existing case.
- Additional categories are stored in the `dispute_categories` table and linked to the original case ID.
- The same category cannot be added twice to the same case.
- The existing case status and case ID are retained when a category is added.
- Existing databases are migrated automatically: the original `disputes.reason` value is copied into `dispute_categories` if it is not already present.
- This is an assignment simulation, not a statement of real bank dispute policy.


## 13. Switching to another transaction
- Users can ask whether they can raise a dispute for another transaction.
- The assistant confirms and asks for a new transaction ID or merchant name.
- A different valid transaction starts a separate dispute flow and can generate a separate case.
- The existing submitted case remains unchanged.
- Users can ask which transaction is currently selected; after viewing case details, the case's transaction is restored as the current reference.


## 14. Duplicate-dispute confirmation safeguard
- Transaction lookup now checks both the legacy `transactions.disputed` flag and the existence of a dispute record.
- Case creation checks the `disputes` table atomically, so stale flags cannot permit a duplicate case.
- If a duplicate is detected during confirmation, the dialogue manager responds with the existing case ID and offers to add a category or view details instead of exposing a traceback.


## 15. Dispute category extraction priority fix
- "Refund not received" and other refund-related wording are classified as `refund_not_received`.
- The refund category is checked before generic "not received" wording.
- "Goods/services not received" and "Service not received" continue to map to `goods_not_received`.
- Regression tests cover both categories to prevent this classification overlap.


## 16. Continue after selecting an existing category
- If a user chooses a category already attached to the case, the assistant explains that it is a duplicate and asks for a different category.
- The dialogue remains in `add_category` state; the next category response is added to the same case.
- This prevents the next category from being mistaken for a new dispute requiring confirmation.


## 17. Transaction switching during category selection
- Transaction IDs are checked before interpreting a message as an additional dispute category.
- A new, undisputed transaction switches the conversation to a separate dispute flow.
- The previous case and its categories remain unchanged.
- If the selected transaction already has a dispute, the assistant identifies its existing case rather than creating a duplicate.
- Merchant-name transaction switching is also supported during the add-category state.


## 18. Direct category selection after case submission
- After a case is submitted, asking for the dispute category list and then entering a category now adds that category to the existing case.
- Already-present categories are rejected with a clear prompt to choose a different category.
- The next valid category is added without requiring the customer to type "another category" again.
- Case ID and submitted status are retained; no new case is created.


## 19. Display remaining categories during add-category flow
- Phrases such as "display other category" and "display list of category" are recognized as category-help requests.
- While adding categories to an existing case, the assistant displays only categories not already attached to that case.
- The add-category dialogue remains active after showing the list, so the user can select a category immediately.


## 20. Application audit trail
- Application events are recorded in the SQLite `audit_logs` table, including chat-turn processing, transaction lookups, dispute creation, and category additions.
- Each record includes a UTC timestamp, session ID when available, event type, transaction ID, case ID, outcome, and a short description.
- The Streamlit **Audit Trail** tab supports filtering by transaction ID, case ID, event type, and outcome, and allows filtered records to be downloaded as CSV.
- Raw user chat messages are not copied into the audit log; the log stores event metadata and a concise processing description.
- The audit log is intended for this synthetic classroom demo and is not a tamper-proof production banking audit system.

## 21. Final formatting and SQLite connection cleanup
- Additional-category prompts use real line breaks instead of displaying literal `\\n` sequences.
- `DatabaseManager._connect()` now closes every SQLite connection in a `finally` block after commit or rollback.
- The connection lifecycle fix addresses ResourceWarnings caused by SQLite's connection context manager not closing the connection automatically.
- Regression tests verify both prompt formatting and connection closure.
