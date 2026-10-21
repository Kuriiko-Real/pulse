package com.howispulse.app;

import android.content.Context;
import android.content.Intent;
import android.graphics.Bitmap;
import android.graphics.Canvas;
import android.graphics.Color;
import android.graphics.Paint;

import androidx.annotation.NonNull;

import androidx.core.app.NotificationCompat;
import androidx.core.app.NotificationManagerCompat;
import androidx.core.app.Person;
import androidx.core.graphics.drawable.IconCompat;

import java.util.Locale;
import java.util.Map;

/**
 * Die Push-Karte der App selbst (Nutzerwunsch 2026-10-20, Entwurf G1 final):
 * MessagingStyle mit Absender-Kreis (Namensanfang), bei Gruppen der
 * Chatname als Unterhaltungstitel, „Pulse" oben rechts und die Zeit unten
 * liefert Android selbst. Die aufgezogene Karte trägt den blauen
 * „Gelesen"-Kasten (Aktion → {@link GelesenEmpfaenger}); das Antippen der
 * Karte öffnet die App.
 *
 * Erreicht wird das über einen reinen DATEN-Push (Gateway-Seite:
 * {@code _build_dm_data_message}, Migration 0109) — der notification-Block
 * des Systems könnte keine dieser Angaben zeigen.
 */
final class PulseKarte {
    /** Derselbe Kanal, den MainActivity und das FCM-Plugin anlegen. */
    static final String KANAL_ID = "messages";
    /** App-Blau (Akzent der Karte und des „Gelesen"-Kastens). */
    private static final int AKZENT = 0xFF2563EB;

    private PulseKarte() {}

    /** Benachrichtigungs-ID je Kanal — deterministisch, damit „Gelesen"
     *  (und spätere Karten desselben Kanals) dieselbe Karte treffen. */
    static int kartenId(@NonNull String kanalId) {
        return kanalId.hashCode();
    }

    /** Baut und zeigt die Karte. {@code daten} = Daten-Payload des Push. */
    static void zeigen(@NonNull Context kontext, Map<String, String> daten) {
        if (daten == null) return;
        String kanalId = daten.get("channel_id");
        if (kanalId == null || kanalId.isEmpty()) return;
        String absender = nichtLeer(daten.get("absender"), "Pulse");
        String text = nichtLeer(daten.get("body"), "Neue Nachricht");
        String gruppe = nichtLeer(daten.get("gruppe"), null);
        long ms = System.currentTimeMillis();
        try {
            ms = Long.parseLong(daten.get("ms"));
        } catch (Exception ignored) {
        }
        int plakette = 0;
        try {
            plakette = Integer.parseInt(daten.get("badge"));
        } catch (Exception ignored) {
        }

        Person person = new Person.Builder()
                .setName(absender)
                .setKey("pulse:" + absender)
                .setIcon(IconCompat.createWithBitmap(anfangskreis(absender)))
                .build();

        NotificationCompat.MessagingStyle style = new NotificationCompat.MessagingStyle(person);
        if (gruppe != null) {
            // Der Gruppen-/Server-Chat steht als Unterhaltungstitel ÜBER der
            // Nachricht — Android liefert „Gruppe · Absender“ von selbst.
            style.setConversationTitle(gruppe);
            style.setGroupConversation(true);
        }
        style.addMessage(new NotificationCompat.MessagingStyle.Message(text, ms, person));

        NotificationCompat.Builder bauer = new NotificationCompat.Builder(kontext, KANAL_ID)
                .setSmallIcon(R.mipmap.ic_launcher)
                .setColor(AKZENT)
                .setStyle(style)
                .setCategory(NotificationCompat.CATEGORY_MESSAGE)
                .setAutoCancel(true)
                .setContentIntent(oeffneApp(kontext))
                .addAction(new NotificationCompat.Action.Builder(
                        null,
                        kontext.getString(R.string.push_gelesen),
                        GelesenEmpfaenger.auftrag(kontext, kanalId)).build());
        if (plakette > 0) bauer.setNumber(plakette);

        NotificationManagerCompat.from(kontext).notify(kartenId(kanalId), bauer.build());
    }

    private static String nichtLeer(String wert, String ersatz) {
        return wert == null || wert.isEmpty() ? ersatz : wert;
    }

    /** Start-Intent der App (Deep-Link-Feinjustierung später — V1 öffnet
     *  die App, der Chat liegt durch die Stapelung ohnehin oben auf). */
    private static android.app.PendingIntent oeffneApp(@NonNull Context kontext) {
        Intent start = kontext.getPackageManager().getLaunchIntentForPackage(kontext.getPackageName());
        if (start == null) start = new Intent();
        start.setFlags(Intent.FLAG_ACTIVITY_NEW_TASK | Intent.FLAG_ACTIVITY_SINGLE_TOP);
        return android.app.PendingIntent.getActivity(
                kontext, "oeffnen".hashCode(), start,
                android.app.PendingIntent.FLAG_IMMUTABLE | android.app.PendingIntent.FLAG_UPDATE_CURRENT);
    }

    /** Kreis mit dem ersten Schriftzeichen des Namens — der Avatar-Ersatz,
     *  solange der Server keine Avatar-Adresse mitliefert. */
    private static Bitmap anfangskreis(@NonNull String name) {
        int seite = 96;
        Bitmap bitmap = Bitmap.createBitmap(seite, seite, Bitmap.Config.ARGB_8888);
        Canvas leinwand = new Canvas(bitmap);
        int[] blaustufen = {0xFF2563EB, 0xFF3B82F6, 0xFF0EA5E9, 0xFF6366F1, 0xFF0284C7};
        Paint kreis = new Paint(Paint.ANTI_ALIAS_FLAG);
        kreis.setColor(blaustufen[Math.abs(name.hashCode()) % blaustufen.length]);
        leinwand.drawCircle(seite / 2f, seite / 2f, seite / 2f, kreis);
        Paint schrift = new Paint(Paint.ANTI_ALIAS_FLAG);
        schrift.setColor(Color.WHITE);
        schrift.setTextSize(seite * 0.46f);
        schrift.setTextAlign(Paint.Align.CENTER);
        schrift.setFakeBoldText(true);
        float basis = seite / 2f - (schrift.descent() + schrift.ascent()) / 2f;
        leinwand.drawText(name.substring(0, 1).toUpperCase(Locale.ROOT), seite / 2f, basis, schrift);
        return bitmap;
    }
}
