package com.howispulse.app;

import android.app.NotificationManager;

import android.content.BroadcastReceiver;
import android.content.Context;
import android.content.Intent;
import android.util.Log;

import androidx.annotation.NonNull;

import com.google.android.gms.tasks.Tasks;
import com.google.firebase.messaging.FirebaseMessaging;

import java.io.OutputStream;
import java.net.HttpURLConnection;
import java.net.URL;
import java.nio.charset.StandardCharsets;
import java.util.concurrent.TimeUnit;

/**
 * Der „Gelesen"-Kasten der Push-Karte (Nutzerwunsch 2026-10-20): markiert
 * den Kanal des Pushes als gelesen, OHNE die App zu öffnen, und nimmt die
 * Karte vom Stapel. Läuft, während die App zu ist — ein JWT ist dort nicht
 * zu haben, deshalb autorisiert der Aufruf sich mit dem FCM-Token selbst
 * (Gateway-Route ``POST /fcm/gelesen``: der Token gehört zu genau einem
 * Konto, und derselbe Server, der ihn speichert, nimmt ihn über denselben
 * TLS-Weg wieder entgegen).
 */
public class GelesenEmpfaenger extends BroadcastReceiver {

    private static final String TAG = "PulsePush";
    /** Produktions-Gateway: Daten-Pushes stammen von dort, dorthin geht
     *  auch das Gelesen-Quittung. */
    private static final String GATEWAY = "https://howispulse.com/api/chat";

    /** Der PendingIntent für die Karten-Aktion. */
    public static android.app.PendingIntent auftrag(@NonNull Context kontext, @NonNull String kanalId) {
        Intent absicht = new Intent(kontext, GelesenEmpfaenger.class);
        absicht.putExtra("channel_id", kanalId);
        int code = kanalId.hashCode();
        return android.app.PendingIntent.getBroadcast(
                kontext, code, absicht,
                android.app.PendingIntent.FLAG_IMMUTABLE | android.app.PendingIntent.FLAG_UPDATE_CURRENT);
    }

    @Override
    public void onReceive(Context kontext, Intent absicht) {
        final String kanalId = absicht == null ? null : absicht.getStringExtra("channel_id");
        if (kanalId == null) return;
        BroadcastReceiver.PendingResult lauf = goAsync();
        new Thread(() -> {
            try {
                String token = Tasks.await(
                        FirebaseMessaging.getInstance().getToken(), 5, TimeUnit.SECONDS);
                quittieren(token, kanalId);
                NotificationManager nm =
                        (NotificationManager) kontext.getSystemService(Context.NOTIFICATION_SERVICE);
                if (nm != null) nm.cancel(PulseKarte.kartenId(kanalId));
            } catch (Exception ausnahme) {
                Log.w(TAG, "gelesen-quittung fehlgeschlagen", ausnahme);
            } finally {
                lauf.finish();
            }
        }, "pulse-gelesen").start();
    }

    private static void quittieren(String token, String kanalId) throws Exception {
        HttpURLConnection verbindung = (HttpURLConnection) new URL(GATEWAY + "/fcm/gelesen")
                .openConnection();
        try {
            verbindung.setRequestMethod("POST");
            verbindung.setRequestProperty("Content-Type", "application/json");
            verbindung.setConnectTimeout(8000);
            verbindung.setReadTimeout(8000);
            verbindung.setDoOutput(true);
            String koerper = "{\"token\":\"" + json(token) + "\",\"channel_id\":" + kanalId + "}";
            try (OutputStream aus = verbindung.getOutputStream()) {
                aus.write(koerper.getBytes(StandardCharsets.UTF_8));
            }
            int stand = verbindung.getResponseCode();
            if (stand < 200 || stand >= 300) {
                Log.w(TAG, "gelesen-quittung http " + stand);
            }
        } finally {
            verbindung.disconnect();
        }
    }

    private static String json(String roh) {
        return roh.replace("\\", "\\\\").replace("\"", "\\\"");
    }
}
