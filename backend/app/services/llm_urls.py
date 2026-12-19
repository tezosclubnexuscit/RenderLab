"""Destination policy for configurable LLM endpoints."""
import ipaddress
import re
import socket
from urllib.parse import quote, urlsplit

import httpx


class LLMEndpointError(ValueError):
    """A destination or model violates the LLM endpoint policy."""


def gemini_model_segment(model: str) -> str:
    name = model.removeprefix("models/")
    if not re.fullmatch(r"[A-Za-z0-9][A-Za-z0-9._-]*", name) or ".." in name:
        raise LLMEndpointError("Invalid Gemini model name.")
    return quote(name, safe="")


def validate_llm_base_url(base_url: str, provider: str) -> httpx.URL:
    if re.search(r"[\s\x00-\x1f\x7f\\?#]", base_url):
        raise LLMEndpointError("LLM endpoints cannot contain whitespace, queries or fragments.")
    try:
        parts = urlsplit(base_url)
        if (
            parts.scheme not in {"http", "https"}
            or not parts.hostname
            or parts.username is not None
            or "%" in parts.netloc
            or parts.port == 0
        ):
            raise ValueError
        url = httpx.URL(base_url.rstrip("/"))
        if url.userinfo or not url.host:
            raise ValueError
    except (ValueError, httpx.InvalidURL):
        raise LLMEndpointError("Use an HTTP or HTTPS LLM endpoint without URL credentials.") from None

    host = url.host
    try:
        addresses = [ipaddress.ip_address(host)]
    except ValueError:
        if provider == "ollama" and host != "localhost":
            raise LLMEndpointError("Ollama endpoints must use a loopback address.")
        try:
            resolved = socket.getaddrinfo(host, url.port, type=socket.SOCK_STREAM)
            addresses = list(dict.fromkeys(ipaddress.ip_address(result[4][0]) for result in resolved))
        except (OSError, ValueError):
            raise LLMEndpointError("The LLM endpoint hostname could not be resolved.") from None
        if not addresses:
            raise LLMEndpointError("The LLM endpoint hostname could not be resolved.")

    local_target = provider == "ollama" or (
        provider == "custom" and (host == "localhost" or host == str(addresses[0]))
    )
    for address in addresses:
        effective = getattr(address, "ipv4_mapped", None) or address
        if effective.is_loopback and local_target:
            continue
        if (
            local_target
            or not effective.is_global
            or effective.is_multicast
            or effective.is_reserved
            or getattr(effective, "is_site_local", False)
        ):
            raise LLMEndpointError("The LLM endpoint resolves to a disallowed address.")
        if url.scheme != "https":
            raise LLMEndpointError("Remote LLM endpoints must use HTTPS.")

    # Prefer IPv4 when localhost offers both families, as Ollama commonly binds to 127.0.0.1.
    address = next((ip for ip in addresses if ip.version == 4 and ip.is_loopback), addresses[0])
    return url.copy_with(host=str(address))


def pinned_request_options(base_url: str) -> dict:
    """Retain HTTP routing and TLS verification for the original hostname."""
    url = httpx.URL(base_url)
    return {
        "headers": {"Host": url.netloc.decode("ascii")},
        "extensions": {"sni_hostname": url.raw_host.decode("ascii")},
    }
