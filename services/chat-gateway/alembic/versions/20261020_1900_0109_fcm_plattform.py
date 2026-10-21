"""FCM-Gerätezeilen tragen ihre Plattform.

Hintergrund (Push-Fehlersuche 2026-10-20, Nutzerbefund „keine Nachrichten
am Android-Handy"): die DM-Pushes gingen bisher als FCM-`notification`-Block
an ALLE Token — Android zeichnete die Karte selbst (nur App-Icon + Text),
und die geplante eigene Karte (MessagingStyle mit Avatar, Gruppenname und
„Gelesen"-Aktion) braucht einen reinen `data`-Push, den die App selbst
verarbeitet. Der ist aber nur für ANDROID-Rows zulässig: ein `data`-Push an
ein iOS-Token würde als stummer APNs-Hintergrundpush ankommen und den
heutigen Alert ersetzen — iOS dürfte davon nichts sehen.

Dazu muss der Server wissen, welche Zeile Android ist. Die App meldet es ab
sofort bei ``POST /fcm/token`` (Feld ``plattform``); alte Zeilen bleiben
``NULL`` und fahren im bisherigen notification-Block weiter (sichere
Richtung: bestehende iPhones verlieren nichts).

Revision ID: 0109_fcm_plattform
Revises: 0107_gruppen_rollen
Create Date: 2026-10-20 18:00:00.000000+00:00
"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

revision: str = "0109_fcm_plattform"
down_revision: str | None = "0108_fcm_plattform_leer"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.add_column(
        "fcm_tokens",
        sa.Column("plattform", sa.Text(), nullable=True),
    )


def downgrade() -> None:
    op.drop_column("fcm_tokens", "plattform")
