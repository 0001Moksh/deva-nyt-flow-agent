"""Custom Exceptions for Deva Backend."""

class AgentError(Exception):
    def __init__(self, message: str, *, user_message: str | None = None):
        super().__init__(message)
        self.user_message = user_message or "An internal error occurred."

class SecurityError(AgentError):
    def __init__(self, message: str):
        super().__init__(message, user_message="⚠️ Security violation detected. Action blocked.")

class AuthorizationError(AgentError):
    def __init__(self, message: str):
        super().__init__(message, user_message="⛔ Permission denied: Insufficient privileges.")

class ValidationError(AgentError):
    def __init__(self, message: str):
        super().__init__(message, user_message=f"❌ Validation failed: {message}")

class RateLimitError(AgentError):
    def __init__(self, message: str = "Rate limit exceeded. Please wait a moment before trying again."):
        super().__init__(message, user_message="⏳ Too many requests. Please slow down.")

class ConfirmationRequiredError(AgentError):
    def __init__(self, confirmation_id: str, message: str, action: str):
        super().__init__(
            f"Confirmation required: {action} (id: {confirmation_id})",
            user_message=f"⚠️ Confirmation required. Run: confirm {confirmation_id}\nDetails: {message}"
        )
        self.confirmation_id = confirmation_id
        self.action = action

class NonRetryableProviderError(AgentError):
    def __init__(self, message: str):
        super().__init__(message, user_message="LLM Provider error cannot be recovered.")
