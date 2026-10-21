"""FCM-Token-Verwaltung (Übergabe P0.1) — Anmelden und Abmelden.

Die Handy-App holt beim Start ein FCM-Registrierungstoken (via
``@capacitor-firebase/messaging``) und meldet es hier an, die Android-App
samt ihren Fähigkeiten (``faehigkeiten``, s. ``fcm_empfaenger.py``); beim
Sign-Out trägt sie es wieder ab. Der Push-Versand selbst lebt in
:mod:`dcc_chat_gateway.fcm`.

Endpunkte
---------
* ``POST   /fcm/token`` — Token speichern/aktualisieren (idempotent).
* ``DELETE /fcm/token`` — Token entfernen (Logout, App-Daten löschen).
* ``POST   /fcm/badge`` — Ungelesen-Stand des wachen Klienten melden.

Der Versand braucht zusätzlich ``FIREBASE_SERVICE_ACCOUNT_KEY`` — ohne ihn
bleibt die Anmeldung trotzdem bestehen, es geht nur nichts raus (graceful
degradation, s. ``fcm.ensure_fcm``).
"""

from __future__ import annotations

from typing import Annotated

from fastapi import APIRouter, HTTPException, Request, Response, status
from pydantic import BaseModel, Field
from sqlalchemy import func, select
from sqlalchemy.dialects.postgresql import insert as pg_insert

from dcc_chat_gateway import badgezaehler
from dcc_chat_gateway.db import SessionDep
from dcc_chat_gateway.fcm_empfaenger import android_faehigkeiten_merken
from dcc_chat_gateway.models import FcmToken
from dcc_chat_gateway.ratelimit import check as ratelimit_check
from dcc_chat_gateway.routes import _geraetetoken as geraetetoken
from dcc_chat_gateway.security import CurrentUser

router = APIRouter(prefix="/fcm", tags=["fcm"])


class FcmTokenIn(BaseModel):
    token: str = Field(min_length=1, max_length=4096)
    #: Gerätelokale, persistierte Kennung des Klienten — der Upsert-Schlüssel
    #: je Gerät (Neuanmeldung upsertet die Zeile des Geräts, s. Modelldoku).
    geraet_id: str = Field(min_length=1, max_length=128)
    #: ``android`` / ``ios`` — entscheidet über die Push-Form (Migration 0109):
    #: nur Android-Zeilen bekommen den reinen Daten-Push (eigene Karte der
    #: App), alles andere den bisherigen notification-Block. Optional, damit
    #: ältere Clients weiter bauen.
    plattform: str | None = Field(default=None, pattern="^(android|ios)$")
    #: Was der Bau von sich sagt (Push-Bughunt 2026-10-20): ``anruf_push``,
    #: ``texte_lokal`` (``fcm_empfaenger.py``). Fehlt das Feld — ein älterer
    #: Bau —, kann das Gerät keins von beiden; unbekannte Werte zählen nicht.
    faehigkeiten: list[Annotated[str, Field(max_length=64)]] | None = Field(
        default=None, max_length=8
    )


class FcmTokenEntfernen(BaseModel):
    token: str = Field(min_length=1, max_length=4096)


class BadgeStand(BaseModel):
    #: Ungelesene Nachrichten über alle Gespräche. ``ge=0``: negative Werte
    #: sind keine Anzahl und sollen hart abgewiesen werden, nicht stillschweigend
    #: auf 0 gezogen — ein Klient, der das sendet, hat einen Fehler.
    anzahl: int = Field(ge=0, le=badgezaehler.OBERGRENZE)


class GelesenIn(BaseModel):
    #: Der FCM-Token — derselbe, dem der Push geschickt wurde. Er ist das
    #: Gerätesecret dieser Anmeldung: unerratbar, sitzt als Extra IN der
    #: Karte und geht hier über denselben TLS-Weg an denselben Server
    #: zurück, der ihn ohnehin speichert.
    token: str = Field(min_length=1, max_length=4096)
    #: Der Kanal, dessen Karte den „Gelesen"-Knopf trug.
    channel_id: int = Field(gt=0)


@router.post("/token", status_code=status.HTTP_204_NO_CONTENT)
async def token_speichern(
    payload: FcmTokenIn,
    session: SessionDep,
    current: CurrentUser,
    request: Request,
) -> Response:
    """Token dieses Geräts speichern oder auffrischen.

    Ein FCM-Token gehört physisch zu genau einem Konto: Zeilen ANDERER Konten
    mit demselben Token werden zuerst entfernt (Spiegel von
    ``notifications.subscribe`` — das Gerät kennt ab sofort nur noch diesen
    Account). Das Drosselband bremst durchgedrehte Clients, nicht den
    normalen Ablauf: der App-Start upsertet einmal, nicht im Takt.
    """
    if not ratelimit_check("fcm_token", current.id):
        raise HTTPException(status.HTTP_429_TOO_MANY_REQUESTS, detail="rate_limited")
    await geraetetoken.upsert(
        session=session,
        modell=FcmToken,
        user_id=current.id,
        geraet_id=payload.geraet_id,
        token=payload.token,
        konflikt_detail="fcm_token_belegt",
        kette=geraetetoken.kette_des_aufrufers(current.payload),
    )
    # Plattform nachziehen (Migration 0109) — der generische Upsert kennt
    # das Feld nicht, und ein Update nach dem Upsert ist idempotent billig.
    if payload.plattform is not None:
        zeile = await session.get(FcmToken, (current.id, payload.geraet_id))
        if zeile is not None and zeile.plattform != payload.plattform:
            zeile.plattform = payload.plattform
            await session.commit()
    await android_faehigkeiten_merken(
        getattr(request.app.state, "redis", None),
        user_id=current.id,
        geraet_id=payload.geraet_id,
        faehigkeiten=payload.faehigkeiten,
    )
    return Response(status_code=status.HTTP_204_NO_CONTENT)


@router.delete("/token", status_code=status.HTTP_204_NO_CONTENT)
async def token_entfernen(
    payload: FcmTokenEntfernen,
    session: SessionDep,
    current: CurrentUser,
) -> Response:
    """Token abmelden (Sign-Out). Still 204 auf einem unbekannten Token —
    die Route ist idempotent und verrät nicht, was fremde Geräte tun."""
    await geraetetoken.entfernen(
        session=session, modell=FcmToken, user_id=current.id, token=payload.token
    )
    return Response(status_code=status.HTTP_204_NO_CONTENT)


@router.post("/badge", status_code=status.HTTP_204_NO_CONTENT)
async def badge_melden(
    payload: BadgeStand,
    request: Request,
    current: CurrentUser,
) -> Response:
    """Den exakten Ungelesen-Stand dieses Kontos übernehmen.

    **Warum der Klient das meldet und nicht der Server rechnet:** Für
    verschlüsselte DMs — den Normalweg — kann der Server die Zahl nicht
    kennen (``badgezaehler``-Modulkopf nennt die beiden Gründe). Der Klient
    hat den Klartext; solange die App wach ist, ist er die Wahrheit und
    überschreibt damit die Fortschreibung, die der Push-Weg betreibt.

    Jedes Gerät desselben Kontos darf melden — der Stand gehört dem Konto.
    Dass zwei Geräte verschiedene Zahlen melden könnten, ist kein Fehlerfall,
    sondern der Normalfall eines ungleichen Lesestands; es gewinnt die
    jüngste Meldung, und das ist richtig: sie kommt vom Gerät, an dem gerade
    jemand sitzt.
    """
    if not ratelimit_check("fcm_badge", current.id):
        raise HTTPException(status.HTTP_429_TOO_MANY_REQUESTS, detail="rate_limited")
    await badgezaehler.setzen(request.app.state.redis, current.id, payload.anzahl)
    return Response(status_code=status.HTTP_204_NO_CONTENT)


@router.post("/gelesen", status_code=status.HTTP_204_NO_CONTENT)
async def gelesen_von_karte(payload: GelesenIn, request: Request, session: SessionDep) -> Response:
    """„Gelesen" aus der Push-Karte (Nutzerwunsch 2026-10-20).

    Die Karte ist ein Daten-Push; ihre „Gelesen"-Aktion läuft, während die
    App zu ist — ein JWT ist dort nicht zu haben. Autorisiert wird deshalb
    mit dem FCM-Token selbst (``GelesenIn.token``): Es gehört zu genau
    einem Konto, ist unerratbar, sitzt als Extra in der Karte dieses
    Geräts und geht über denselben TLS-Weg an denselben Server zurück, der
    es ohnehin speichert. Der Lesestand wandert mit Monotonie-Guard in
    DM- oder Gruppen-Lesestand (bis zur jüngsten Nachricht des Kanals),
    und der Ungelesen-Zähler des Kontos wird auf 0 gezogen — das wache
    Gerät korrigiert ihn ohnehin bei der nächsten Rückkehr
    (``badge_melden``). Still 404 auf fremden Tokens/Kanälen — die Route
    verrät nicht, was fremde Geräte tun.
    """
    from dcc_chat_gateway.models import (
        DirectMessageChannel,
        DmLesestand,
        GruppenLesestand,
        Message,
        PrivateGroupChannel,
        PrivateGroupMember,
    )

    zeile = (
        await session.execute(select(FcmToken).where(FcmToken.token == payload.token))
    ).scalar_one_or_none()
    if zeile is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, detail="not_found")
    user_id = zeile.user_id

    neuester = await session.scalar(
        select(func.max(Message.id)).where(Message.channel_id == payload.channel_id)
    )
    if neuester is None:
        return Response(status_code=status.HTTP_204_NO_CONTENT)

    kanal = await session.get(DirectMessageChannel, payload.channel_id)
    if kanal is not None:
        if user_id not in (kanal.user_a_id, kanal.user_b_id):
            raise HTTPException(status.HTTP_404_NOT_FOUND, detail="not_found")
        stmt = (
            pg_insert(
                DmLesestand
            )
            .values(
                channel_id=kanal.id,
                user_id=user_id,
                last_read_message_id=neuester,
            )
            .on_conflict_do_update(
                index_elements=[DmLesestand.channel_id, DmLesestand.user_id],
                set_={
                    "last_read_message_id": neuester,
                    "gelesen_am": func.now(),
                },
                where=neuester > DmLesestand.last_read_message_id,
            )
        )
        await session.execute(stmt)
    else:
        gruppe = await session.get(PrivateGroupChannel, payload.channel_id)
        if gruppe is None:
            raise HTTPException(status.HTTP_404_NOT_FOUND, detail="not_found")
        mitglied = (
            await session.execute(
                select(PrivateGroupMember).where(
                    PrivateGroupMember.gruppe_id == payload.channel_id,
                    PrivateGroupMember.user_id == user_id,
                )
            )
        ).scalar_one_or_none()
        if mitglied is None:
            raise HTTPException(status.HTTP_404_NOT_FOUND, detail="not_found")
        stmt = (
            pg_insert(
                GruppenLesestand
            )
            .values(
                gruppe_id=gruppe.id,
                user_id=user_id,
                last_read_message_id=neuester,
            )
            .on_conflict_do_update(
                index_elements=[GruppenLesestand.gruppe_id, GruppenLesestand.user_id],
                set_={
                    "last_read_message_id": neuester,
                    "gelesen_am": func.now(),
                },
                where=neuester > GruppenLesestand.last_read_message_id,
            )
        )
        await session.execute(stmt)
    await session.commit()
    # Ungelesen-Zähler auf 0 — best-effort, ohne Redis kein Fehler.
    redis = getattr(request.app.state, "redis", None)
    if redis is not None:
        try:
            await badgezaehler.setzen(redis, user_id, 0)
        except Exception:  # noqa: BLE001 — der Lesestand steht schon
            pass
    return Response(status_code=status.HTTP_204_NO_CONTENT)


__all__ = ["router"]
