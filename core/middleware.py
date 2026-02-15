from __future__ import annotations

import time
import uuid

from django.utils.deprecation import MiddlewareMixin

from .models import ApiRequestLog, TenantAuditEvent
from .tenancy import get_active_company


def _resolve_ip_address(request):
    forwarded = request.META.get("HTTP_X_FORWARDED_FOR", "")
    if forwarded:
        return forwarded.split(",")[0].strip()
    return request.META.get("REMOTE_ADDR", "")


def _guess_resource(path):
    # /api/<resource>/<id>/...
    segments = [segment for segment in path.strip("/").split("/") if segment]
    if len(segments) < 2:
        return "", ""
    resource_type = segments[1]
    resource_id = segments[2] if len(segments) >= 3 and segments[2].isdigit() else ""
    return resource_type, resource_id


class TenantContextMiddleware(MiddlewareMixin):
    """
    Resolves active tenant context once per request and stores it on request.active_company.
    """

    def process_request(self, request):
        user = getattr(request, "user", None)
        if not user or not getattr(user, "is_authenticated", False):
            return
        try:
            get_active_company(request, required=False, allow_superuser=True)
        except Exception:
            request.active_company = None
            request.company_role = None


class ApiRequestLogMiddleware(MiddlewareMixin):
    """
    Writes API request timing/metadata records for observability.
    """

    def process_request(self, request):
        request._tb_request_start = time.perf_counter()
        request.request_id = uuid.uuid4().hex

    def process_response(self, request, response):
        request_id = getattr(request, "request_id", "") or uuid.uuid4().hex
        response["X-Request-ID"] = request_id

        if not request.path.startswith("/api/"):
            return response

        started = getattr(request, "_tb_request_start", None)
        duration_ms = int((time.perf_counter() - started) * 1000) if started else 0
        user = getattr(request, "user", None)
        company = getattr(request, "active_company", None)

        try:
            ApiRequestLog.objects.create(
                company=company,
                user=user if getattr(user, "is_authenticated", False) else None,
                request_id=request_id,
                method=request.method,
                path=request.path[:255],
                query_string=(request.META.get("QUERY_STRING", "") or "")[:255],
                status_code=int(getattr(response, "status_code", 0) or 0),
                duration_ms=max(0, duration_ms),
                response_size=int(response.get("Content-Length", 0) or 0),
                ip_address=_resolve_ip_address(request)[:64],
                user_agent=(request.META.get("HTTP_USER_AGENT", "") or "")[:255],
            )
        except Exception:
            # Observability must not break the business flow.
            pass

        return response


class TenantAuditMiddleware(MiddlewareMixin):
    """
    Captures write operations as tenant-level audit events.
    """

    def process_response(self, request, response):
        if not request.path.startswith("/api/"):
            return response
        if request.method in {"GET", "HEAD", "OPTIONS"}:
            return response
        user = getattr(request, "user", None)
        if not user or not getattr(user, "is_authenticated", False):
            return response

        company = getattr(request, "active_company", None)
        resource_type, resource_id = _guess_resource(request.path)
        status_code = int(getattr(response, "status_code", 0) or 0)
        action = f"api.{request.method.lower()}"

        try:
            TenantAuditEvent.objects.create(
                company=company,
                user=user,
                action=action,
                resource_type=resource_type,
                resource_id=resource_id,
                method=request.method,
                path=request.path[:255],
                ip_address=_resolve_ip_address(request)[:64],
                user_agent=(request.META.get("HTTP_USER_AGENT", "") or "")[:255],
                request_id=(getattr(request, "request_id", "") or "")[:64],
                details={
                    "status_code": status_code,
                    "query_string": request.META.get("QUERY_STRING", ""),
                },
            )
        except Exception:
            pass

        return response
