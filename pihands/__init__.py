"""pihands — a minimal pi-style coding agent harness powered by the OpenHands SDK."""

import logging
import os
import warnings

# Keep the OpenHands SDK startup banner out of pihands' output.
os.environ.setdefault("OPENHANDS_SUPPRESS_BANNER", "1")
# Quiet the SDK's INFO logs (tool loading, state dumps).
os.environ.setdefault("LOG_LEVEL", "WARNING")

# authlib.jose emits a deprecation warning at import and re-installs an "always"
# filter for it; import it once here under a clean suppression so the SDK's
# later import stays silent.
with warnings.catch_warnings():
    warnings.simplefilter("ignore")
    try:
        # authlib.deprecate installs an "always" filter on import; override it
        # afterwards, then import authlib.jose so the SDK's later import is silent.
        import authlib.deprecate  # noqa: F401
    except Exception:  # pragma: no cover
        pass
    warnings.simplefilter("ignore")
    try:
        import authlib.jose  # noqa: F401
    except Exception:  # pragma: no cover - authlib is a hard dependency
        pass

# The event store warns about its own .eventlog.lock file on resume; drop that noise.
logging.getLogger("openhands.sdk.conversation.event_store").setLevel(logging.ERROR)

__version__ = "0.1.0"
