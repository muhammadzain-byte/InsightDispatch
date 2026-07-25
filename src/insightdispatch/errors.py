"""Domain-specific errors surfaced by the command-line interface."""


class InsightDispatchError(Exception):
    """Base class for expected, user-actionable failures."""


class ConfigurationError(InsightDispatchError):
    """Raised when a requested integration is not configured."""


class DatasetError(InsightDispatchError):
    """Raised when input discovery or CSV parsing fails."""


class OutputError(InsightDispatchError):
    """Raised when a local artifact cannot be created."""


class IntegrationError(InsightDispatchError):
    """Raised when an explicitly requested remote integration fails."""
