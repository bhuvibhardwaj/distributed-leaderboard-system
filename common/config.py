import os


DEFAULT_CERTFILE = os.getenv("CERTFILE", "certs/server.crt")
DEFAULT_KEYFILE = os.getenv("KEYFILE", "certs/server.key")
DEFAULT_CAFILE = os.getenv("CAFILE", "certs/server.crt")
DEFAULT_NODE_SECRET = os.getenv("NODE_SHARED_SECRET", "node-secret-change-me")
DEFAULT_SESSION_TTL_MINUTES = int(os.getenv("SESSION_TTL_MINUTES", "120"))
DEFAULT_ABNORMAL_SCORE_THRESHOLD = int(os.getenv("ABNORMAL_SCORE_THRESHOLD", "100000"))
