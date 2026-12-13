class Chatbot:
    """Small facade for applications that want a direct chatbot interface."""
    def __init__(self, app_controller):
        self.app_controller = app_controller

    def reply(self, message, session_id="default"):
        return self.app_controller.process_message(message, session_id)
