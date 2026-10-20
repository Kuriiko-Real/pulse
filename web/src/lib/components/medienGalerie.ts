/**
 * Register für den Medien-Betrachter im Chat (Nutzerwunsch 2026-10-20):
 * Tippen auf ein Foto oder Video öffnet den Vollbild-Viewer, und Wischen
 * blättert durch ALLE im Chat sichtbaren Medien — nicht nur die der eigenen
 * Nachricht. Die Nachricht zeilen melden ihre Medien hier an, solange sie
 * mountet sind (virtualisierte Liste!); der Betrachter liest die
 * `data-galerie-id`-Knoten im DOM und schlägt sie hier nach. So kennt er
 * auch Anhänge ANDERER Nachrichten-Instanzen, inklusive Autor und Uhrzeit.
 */
import type { Attachment } from '$lib/api/types';

export interface GalerieEintrag {
  /** Attachment-Id — zugleich `data-galerie-id` am Bubble-Element. */
  id: string;
  /** Wahr bei Videos (Abspielen über die zwei Slots), falsch bei Fotos
   *  (Vollbild über AutoRefreshImage). */
  video: boolean;
  /** Video → die fertige (ggf. entschlüsselte) Quelle; Foto → der
   *  Anzeige-src für `AutoRefreshImage` (`anhang` trägt ggf. den Schlüssel). */
  url: string;
  /** Nur bei Fotos: das Attachment selbst (Vollauflösung im Betrachter). */
  anhang: Attachment | null;
  /** Kopfzeile im Betrachter: Absendername + Versand-Uhrzeit. */
  autor: string;
  zeit: string;
}

const eintraege = new Map<string, GalerieEintrag>();

export function galerieMerken(eintrag: GalerieEintrag): void {
  eintraege.set(eintrag.id, eintrag);
}

export function galerieVergessen(id: string): void {
  eintraege.delete(id);
}

export function galerieHolen(id: string): GalerieEintrag | undefined {
  return eintraege.get(id);
}
