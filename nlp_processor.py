from intent_classifier import IntentClassifier

class NLPProcessor:
    def __init__(self):
        self.intent_classifier = IntentClassifier()

    def classify(self, text):
        return self.intent_classifier.predict(text)
