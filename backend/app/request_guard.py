from os import getenv
from urllib.parse import urlsplit

from fastapi import HTTPException, Request
from fastapi.responses import JSONResponse


LOCAL_ORIGINS = {
    f"http://{host}:{port}"
    for host in ("localhost", "127.0.0.1", "[::1]")
    for port in (5173, 5174, 8000)
}
ALLOWED_ORIGINS = LOCAL_ORIGINS | {
    origin.strip().rstrip("/")
    for origin in getenv("RENDERLAB_ALLOWED_ORIGINS", "").split(",")
    if origin.strip()
}
MUTATION_METHODS = {"POST", "PUT", "PATCH", "DELETE"}


def trusted_browser_request(request: Request) -> bool:
    """Check browser-controlled origin data, including for proxied requests."""
    origin = request.headers.get("origin")
    if origin is not None:
        return origin in ALLOWED_ORIGINS

    referer = request.headers.get("referer")
    if referer is not None:
        try:
            url = urlsplit(referer)
        except ValueError:
            return False
        return f"{url.scheme}://{url.netloc}" in ALLOWED_ORIGINS

    # Originless API clients can use the local API. A browser with fetch
    # metadata must have supplied an allowed Origin or Referer above.
    return "sec-fetch-site" not in request.headers


def require_host_action(request: Request) -> None:
    # A custom header forces a browser preflight across origins.
    if (
        not trusted_browser_request(request)
        or request.headers.get("x-renderlab-token") != "local-action"
    ):
        raise HTTPException(status_code=403, detail="RenderLab host action denied")


async def guard_browser_mutations(request: Request, call_next):
    if (
        request.url.path.startswith("/api/")
        and request.method in MUTATION_METHODS
        and not trusted_browser_request(request)
    ):
        return JSONResponse({"detail": "RenderLab request origin denied"}, status_code=403)
    return await call_next(request)
