from __future__ import annotations

import json
from datetime import timedelta
from typing import Dict, Optional
from urllib import request as urlrequest

from django.conf import settings
from django.core.mail import send_mail
from django.db import models
from django.utils import timezone

from .models import CommunicationDelivery, CommunicationTemplate


class SafeFormatDict(dict):
    def __missing__(self, key):
        return "{" + key + "}"


def render_with_context(value: str, context: Optional[Dict]) -> str:
    text = value or ""
    if not context:
        return text
    return text.format_map(SafeFormatDict(context))


def resolve_template(company, template_key: str, channel: str, locale: str = "en") -> Optional[CommunicationTemplate]:
    if not template_key:
        return None
    template = (
        CommunicationTemplate.objects.filter(
            company=company,
            template_key=template_key,
            channel=channel,
            locale=locale,
            is_active=True,
        )
        .order_by("-updated_at")
        .first()
    )
    if template:
        return template
    return (
        CommunicationTemplate.objects.filter(
            company__isnull=True,
            template_key=template_key,
            channel=channel,
            locale=locale,
            is_active=True,
        )
        .order_by("-updated_at")
        .first()
    )


def queue_delivery(
    *,
    company,
    channel: str,
    to_address: str,
    to_name: str = "",
    template_key: str = "",
    locale: str = "en",
    subject: str = "",
    body: str = "",
    context: Optional[Dict] = None,
    related_model: str = "",
    related_id: str = "",
    requested_by=None,
    max_attempts: int = 5,
) -> CommunicationDelivery:
    ctx = context or {}
    template = resolve_template(company, template_key, channel, locale=locale) if template_key else None

    final_subject = subject
    final_body = body
    if template:
        final_subject = final_subject or template.subject
        final_body = final_body or template.body_text
    final_subject = render_with_context(final_subject, ctx)
    final_body = render_with_context(final_body, ctx)

    return CommunicationDelivery.objects.create(
        company=company,
        template=template,
        channel=channel,
        to_address=to_address,
        to_name=to_name,
        subject=final_subject,
        rendered_body=final_body,
        context=ctx,
        related_model=related_model,
        related_id=str(related_id or ""),
        requested_by=requested_by,
        max_attempts=max(1, int(max_attempts)),
        status="queued",
    )


def _send_whatsapp(delivery: CommunicationDelivery):
    webhook_url = getattr(settings, "WHATSAPP_WEBHOOK_URL", "") or ""
    if not webhook_url:
        # Dev-safe fallback so workflows remain testable without provider setup.
        return "mock-whatsapp-message-id"

    payload = json.dumps(
        {
            "to": delivery.to_address,
            "name": delivery.to_name,
            "message": delivery.rendered_body,
            "subject": delivery.subject,
            "context": delivery.context,
        }
    ).encode("utf-8")
    req = urlrequest.Request(webhook_url, data=payload, method="POST")
    req.add_header("Content-Type", "application/json")
    with urlrequest.urlopen(req, timeout=10) as resp:
        body = resp.read().decode("utf-8", errors="ignore")
    return body[:120] or "whatsapp-provider-response"


def deliver_communication(delivery: CommunicationDelivery):
    if delivery.status in {"sent", "cancelled"}:
        return delivery

    now = timezone.now()
    delivery.attempts = (delivery.attempts or 0) + 1
    delivery.last_attempt_at = now
    delivery.last_error = ""
    delivery.save(update_fields=["attempts", "last_attempt_at", "last_error", "updated_at"])

    try:
        if delivery.channel == "email":
            send_mail(
                subject=delivery.subject or "TradeBox Notification",
                message=delivery.rendered_body or "",
                from_email=getattr(settings, "DEFAULT_FROM_EMAIL", "noreply@tradebox.local"),
                recipient_list=[delivery.to_address],
                fail_silently=False,
            )
            provider_ref = "smtp"
        elif delivery.channel == "whatsapp":
            provider_ref = _send_whatsapp(delivery)
        else:
            raise ValueError(f"Unsupported channel: {delivery.channel}")

        delivery.status = "sent"
        delivery.sent_at = now
        delivery.provider_message_id = provider_ref or ""
        delivery.next_retry_at = None
        delivery.last_error = ""
        delivery.save(
            update_fields=[
                "status",
                "sent_at",
                "provider_message_id",
                "next_retry_at",
                "last_error",
                "updated_at",
            ]
        )
    except Exception as exc:
        delivery.last_error = str(exc)
        if delivery.attempts < delivery.max_attempts:
            delivery.status = "retrying"
            delay_minutes = min(60, max(1, 2 ** (delivery.attempts - 1)))
            delivery.next_retry_at = now + timedelta(minutes=delay_minutes)
        else:
            delivery.status = "failed"
            delivery.next_retry_at = None
        delivery.save(update_fields=["status", "next_retry_at", "last_error", "updated_at"])
    return delivery


def process_pending_deliveries(limit: int = 100):
    now = timezone.now()
    queued = (
        CommunicationDelivery.objects.filter(status__in=["queued", "retrying"])
        .filter(models.Q(next_retry_at__isnull=True) | models.Q(next_retry_at__lte=now))
        .order_by("created_at")[: max(1, int(limit))]
    )
    processed = 0
    sent = 0
    failed = 0
    for delivery in queued:
        processed += 1
        updated = deliver_communication(delivery)
        if updated.status == "sent":
            sent += 1
        elif updated.status == "failed":
            failed += 1
    return {
        "processed": processed,
        "sent": sent,
        "failed": failed,
        "timestamp": now.isoformat(),
    }
