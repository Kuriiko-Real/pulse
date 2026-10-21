"""Leerer Übergang — der Inhalt zog auf die Revision 0109 um.

Diese Datei liegt auf dem gemeinsamen Dev-Stack (tar-Sync löscht nicht) und
erzeugte dort einen zweiten Alembic-Head, nachdem die echte Migration auf
0109 umnummeriert hatte (Michael hatte parallel 0108_webpush_kette auf main).
Sie tut nichts und trägt nur die Historie, damit der Stack wieder eine
einzige Spitze hat. Auf einer frischen Auslieferung (Produktion) ist sie
ebenfalls enthalten und genauso wirkungslos.

Revision ID: 0108_fcm_plattform_leer
Revises: 0108_webpush_kette
Create Date: 2026-10-20 19:30:00.000000+00:00
"""

from collections.abc import Sequence

revision: str = "0108_fcm_plattform_leer"
down_revision: str | None = "0108_webpush_kette"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    # Die Spalte kommt in 0109_fcm_plattform.
    return


def downgrade() -> None:
    return
