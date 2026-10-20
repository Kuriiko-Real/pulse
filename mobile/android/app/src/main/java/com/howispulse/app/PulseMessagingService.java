package com.howispulse.app;

import android.util.Log;

import androidx.annotation.NonNull;

import com.google.firebase.messaging.FirebaseMessagingService;
import com.google.firebase.messaging.RemoteMessage;

import java.util.Map;

/**
 * Ersetzt den MessagingService des @capacitor-firebase/messaging-Plugins
 * (Manifest: tools:node="replace"): DATEN-Pushes mit unserem Payload
 * („type=dm", Migration 0108) werden zur eigenen Karte ({@link PulseKarte});
 * alles andere — insbesondere die notification-Block-Pushes, deren
 * Vordergrund-Weiterleitung ans Web das Plugin besorgt — läuft unverändert
 * in den Plugin-Pfad.
 */
public class PulseMessagingService extends FirebaseMessagingService {

    private static final String TAG = "PulsePush";

    @Override
    public void onNewToken(@NonNull String token) {
        // Plugin-Verhalten erhalten: der Token-Wechsel erreicht die JS-Seite.
        io.capawesome.capacitorjs.plugins.firebase.messaging.FirebaseMessagingPlugin.onNewToken(token);
    }

    @Override
    public void onMessageReceived(@NonNull RemoteMessage nachricht) {
        Map<String, String> daten = nachricht.getData();
        if ("dm".equals(daten.get("type")) && daten.containsKey("channel_id")) {
            Log.d(TAG, "daten-push empfangen fuer kanal " + daten.get("channel_id"));
            PulseKarte.zeigen(this, daten);
            return;
        }
        io.capawesome.capacitorjs.plugins.firebase.messaging.FirebaseMessagingPlugin.onMessageReceived(nachricht);
    }
}
