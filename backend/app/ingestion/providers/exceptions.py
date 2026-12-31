
class ProviderError(Exception):
    """Base exception for market data providers."""


class ProviderUnavailableError(ProviderError):
    """Provider is unavailable or unreachable."""


class ProviderAuthenticationError(ProviderError):
    """Provider authentication failed."""


class ProviderRateLimitError(ProviderError):
    """Provider rate limit has been exceeded."""


class ProviderDataError(ProviderError):
    """Provider returned invalid or incomplete data."""


class UnsupportedProviderOperationError(ProviderError):
    """Provider does not support the requested operation."""
