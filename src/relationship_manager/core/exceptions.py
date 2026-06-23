class RelationshipManagerError(Exception):
    """Base exception for application-specific failures."""


class ExternalProviderError(RelationshipManagerError):
    """Raised when an external provider fails or returns invalid data."""


class HumanEscalationRequired(RelationshipManagerError):
    """Raised when the conversation must be transferred to a human."""
