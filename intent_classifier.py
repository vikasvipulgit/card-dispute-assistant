import re

class IntentClassifier:
    RULES = {
        "greeting": ["hello", "hi", "good morning", "good afternoon"],
        "dispute": ["dispute", "wrong transaction", "incorrect transaction", "chargeback", "report a payment"],
        "unauthorized": ["unauthorized", "didn't make", "did not make", "not mine", "without my permission", "fraud"],
        "case_details": ["give details", "show details", "details of", "case details", "dispute details", "view case"],
        "status": ["case status", "dispute status", "status of", "check my case", "check status"],
        "case_cancel_question": ["should i cancel", "shall i cancel", "can i cancel", "how do i cancel",
                                 "should i close", "shall i close", "can i close", "close or cancel"],
        "case_action_request": ["cancel dispute case", "cancel the dispute case", "cancel my dispute",
                                "close dispute case", "close the dispute case", "close my dispute",
                                "cancel or close dispute case", "cancel or close the dispute case"],
        "duplicate_case_question": ["another case", "same transaction", "duplicate case", "create another",
                                    "raise another case", "new case for the same"],
        "add_category": ["add another category", "add category", "another category", "additional category",
                         "add another reason", "add reason", "add one more category", "include another category"],
        "new_transaction_question": [
            "another transaction", "different transaction", "new transaction",
            "another transaction id", "different transaction id", "new transaction id",
            "raise dispute for another", "dispute another transaction",
            "can i raise", "whether i can raise"
        ],
        "selected_transaction_question": [
            "which transaction", "what transaction", "selected transaction",
            "transaction id is selected", "which transaction id", "current transaction"
        ],
        "dispute_category_help": ["dispute category", "dispute categories", "what categories", "which category",
                                  "what are the categories", "list dispute reasons", "dispute reason options",
                                  "provide the dispute category", "display other category",
                                  "display other categories", "display list of category",
                                  "display list of categories", "show other category",
                                  "show other categories", "show category list", "list categories"],
        "transaction_id_help": ["what is transaction id", "what is a transaction id", "where is transaction id",
                                "find transaction id", "transaction id means", "what does transaction id mean"],
        "help": ["help", "how does this work", "what can you do"],
    }
    CANCEL_COMMAND_PATTERNS = (
        r"^(?:cancel|stop|abort)(?:\s+(?:this|the)\s+(?:dispute|request|conversation))?[.! ]*$",
        r"^(?:never mind|nevermind|forget it|start over|reset conversation)[.! ]*$",
        r"^(?:i want to|please|can you)\s+(?:cancel|stop)\s+(?:this|the)\s+(?:dispute|request|conversation)[.! ]*$",
    )

    def predict(self, text):
        value = (text or "").strip().lower()
        if any(phrase in value for phrase in self.RULES["case_cancel_question"]):
            return "case_cancel_question"
        # Distinguish a request to change an existing case from cancelling only
        # the current, unsubmitted conversation.
        if (any(phrase in value for phrase in self.RULES["case_action_request"])
                or re.search(r"\b(?:cancel|close)\b.*\b(?:case|dispute)\b", value)):
            return "case_action_request"
        if any(re.fullmatch(pattern, value) for pattern in self.CANCEL_COMMAND_PATTERNS):
            return "cancel"
        if re.search(r"\b(?:hi|hello)\b", value) or any(
            phrase in value for phrase in ("good morning", "good afternoon")
        ):
            return "greeting"
        for intent in (
            "case_details", "status", "add_category", "duplicate_case_question",
            "new_transaction_question", "selected_transaction_question",
            "dispute_category_help", "transaction_id_help",
            "unauthorized", "help", "dispute"
        ):
            if any(term in value for term in self.RULES[intent]):
                return intent
        return "unknown"
