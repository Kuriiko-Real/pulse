<script lang="ts">
  import { goto } from '$app/navigation';
  import { Button } from '$lib/components/ui/button/index.js';
  import { m } from '$lib/paraglide/messages.js';
  import MicIcon from '@lucide/svelte/icons/mic';
  import MicOffIcon from '@lucide/svelte/icons/mic-off';
  import ShieldIcon from '@lucide/svelte/icons/shield';
  import HeadphonesIcon from '@lucide/svelte/icons/headphones';
  import HeadphoneOffIcon from '@lucide/svelte/icons/headphone-off';
  import Volume2Icon from '@lucide/svelte/icons/volume-2';
  import { voice } from '$lib/voice/livekit.svelte';
  import { guilds } from '$lib/stores/guilds.svelte';
  import { voicePresence } from '$lib/stores/voicePresence.svelte';
  import { currentServerUserId } from '$lib/stores/currentServerUser';
  import { guildIconSrc } from '$lib/guildIcon';
  import { onMount } from 'svelte';
  import { haptikTicken } from '$lib/platform/haptik';

  const POS_KEY = 'pulse.voiceKreisPos';
  const MOVE_TOLERANZ = 8;
  const KREIS_GROESSE = 64;
  const RAND = 8;

  let offen = $state(false);
  /** Freie Position in px (Mitte/Ecke links-oben des Kreises, im Viewport geklemmt). */
  let posX = $state<number | null>(null);
  let posY = $state<number | null>(null);
  let ziehen = $state(false);

  let drueckt = false;
  let startX = 0;
  let startY = 0;
  let offsetX = 0;
  let offsetY = 0;
  let hatGezogen = false;

  function klemmen(x: number, y: number): { x: number; y: number } {
    const w = window.innerWidth || 360;
    const h = window.innerHeight || 720;
    return {
      x: Math.min(w - KREIS_GROESSE - RAND, Math.max(RAND, x)),
      y: Math.min(h - KREIS_GROESSE - RAND, Math.max(RAND, y))
    };
  }

  onMount(() => {
    const w = window.innerWidth || 360;
    const h = window.innerHeight || 720;
    let x = w - KREIS_GROESSE - 12;
    let y = Math.round(h * 0.58);
    try {
      const raw = localStorage.getItem(POS_KEY);
      if (raw) {
        const parsed = JSON.parse(raw) as { x?: unknown; y?: unknown };
        if (typeof parsed.x === 'number' && Number.isFinite(parsed.x)) x = parsed.x;
        if (typeof parsed.y === 'number' && Number.isFinite(parsed.y)) y = parsed.y;
      }
    } catch {
      /* ignore invalid storage */
    }
    const geklemmt = klemmen(x, y);
    posX = geklemmt.x;
    posY = geklemmt.y;
  });

  function posSpeichern() {
    if (posX === null || posY === null) return;
    try {
      localStorage.setItem(POS_KEY, JSON.stringify({ x: Math.round(posX), y: Math.round(posY) }));
    } catch {
      /* ignore */
    }
  }

  function startZiehen(x: number, y: number) {
    drueckt = true;
    startX = x;
    startY = y;
    offsetX = x - (posX ?? 0);
    offsetY = y - (posY ?? 0);
    hatGezogen = false;
  }

  function bewegeZiehen(x: number, y: number): boolean {
    if (!drueckt) return false;
    if (!ziehen) {
      const dx = Math.abs(x - startX);
      const dy = Math.abs(y - startY);
      if (dx <= MOVE_TOLERANZ && dy <= MOVE_TOLERANZ) return false;
      ziehen = true;
      hatGezogen = true;
      offen = false;
    }
    const geklemmt = klemmen(x - offsetX, y - offsetY);
    posX = geklemmt.x;
    posY = geklemmt.y;
    return true;
  }

  function endeZiehen() {
    if (!drueckt) return;
    drueckt = false;
    if (ziehen) {
      ziehen = false;
      posSpeichern();
    }
  }

  function onTouchStart(e: TouchEvent) {
    const t = e.touches[0];
    if (!t) return;
    startZiehen(t.clientX, t.clientY);
  }

  function onTouchMove(e: TouchEvent) {
    const t = e.touches[0];
    if (!t) return;
    if (bewegeZiehen(t.clientX, t.clientY)) {
      e.preventDefault();
    }
  }

  function onTouchEnd() {
    endeZiehen();
  }

  function onMouseDown(e: MouseEvent) {
    if (e.button !== 0) return;
    startZiehen(e.clientX, e.clientY);
    const onMove = (ev: MouseEvent) => bewegeZiehen(ev.clientX, ev.clientY);
    const onUp = () => {
      endeZiehen();
      window.removeEventListener('mousemove', onMove);
      window.removeEventListener('mouseup', onUp);
    };
    window.addEventListener('mousemove', onMove);
    window.addEventListener('mouseup', onUp);
  }

  function onGriffKlick() {
    if (hatGezogen) {
      hatGezogen = false;
      return;
    }
    haptikTicken();
    offen = !offen;
  }

  function zumKanal() {
    haptikTicken();
    offen = false;
    const cid = voice.channelId;
    if (!cid) return;
    const gid = guilds.guildIdForChannel(cid);
    if (gid) void goto(`/app/guilds/${gid}/channels/${cid}`);
  }

  let aktuellerServer = $derived.by(() => {
    const cid = voice.channelId;
    if (!cid) return null;
    const gid = guilds.guildIdForChannel(cid);
    return gid ? (guilds.byId[gid] ?? null) : null;
  });

  let serverBildUrl = $derived(
    aktuellerServer?.icon_url
      ? guildIconSrc(
          aktuellerServer.icon_url,
          typeof window !== 'undefined' ? window.location.origin : undefined
        )
      : null
  );

  const selfContext = $derived.by(() => {
    const cid = voice.channelId;
    const uid = currentServerUserId();
    return cid && uid ? { cid, uid } : null;
  });

  let selfForceMuted = $derived(
    selfContext ? voicePresence.isForceMuted(selfContext.cid, selfContext.uid) : false
  );
  let selfForceDeafened = $derived(
    selfContext ? voicePresence.isForceDeafened(selfContext.cid, selfContext.uid) : false
  );

  let stummOderTaub = $derived(!voice.micEnabled || selfForceMuted || voice.deafened);
  const btnCls = 'size-12 rounded-full shadow-md';
  const iconCls = 'size-5';
</script>

{#if offen}
  <button
    type="button"
    class="fixed inset-0 z-40 bg-black/20"
    aria-label={m.voice_bar_label()}
    onclick={() => (offen = false)}
  ></button>
{/if}

<div
  class="fixed z-50 flex flex-col items-center"
  style={posX !== null && posY !== null
    ? `left: ${posX}px; top: ${posY}px;`
    : 'right: 12px; top: 58%;'}
  data-testid="voice-control-bar"
>
  <!-- Verschiebbarer runder Sprachkanal-Kreis -->
  <button
    type="button"
    class="border-border relative flex size-16 touch-none select-none items-center justify-center rounded-full border shadow-xl backdrop-blur-md transition-transform {stummOderTaub
      ? 'bg-destructive/95 text-destructive-foreground'
      : 'bg-bg-input/95 text-text-bright'} {ziehen ? 'scale-110 ring-2 ring-primary' : 'active:scale-95'}"
    ontouchstart={onTouchStart}
    ontouchmove={onTouchMove}
    ontouchend={onTouchEnd}
    ontouchcancel={onTouchEnd}
    onmousedown={onMouseDown}
    oncontextmenu={(e) => e.preventDefault()}
    onclick={onGriffKlick}
    aria-label={voice.channelName ?? m.voice_bar_label()}
    data-testid="voice-halbkreis-griff"
  >
    <span
      class="border-bg-input absolute right-1 top-1 size-3.5 rounded-full border-2 {voice.connecting
        ? 'bg-warning'
        : 'bg-success'}"
      aria-hidden="true"
    ></span>
    {#if voice.deafened}
      <HeadphoneOffIcon class="size-7" />
    {:else if !voice.micEnabled || selfForceMuted}
      <MicOffIcon class="size-7" />
    {:else}
      <Volume2Icon class="size-7" />
    {/if}
  </button>

  <!-- Vertikale Aktions-Liste nach unten unter dem Kreis -->
  {#if offen}
    <div
      class="border-border bg-bg-input/95 mt-2 flex flex-col gap-2 rounded-2xl border p-2 shadow-2xl backdrop-blur-md"
      data-testid="voice-halbkreis-liste"
    >
      <Button
        variant={voice.micEnabled && !selfForceMuted ? 'secondary' : 'destructive'}
        size="icon-sm"
        class="{btnCls} relative"
        onclick={() => {
          haptikTicken();
          voice.toggleMic();
        }}
        disabled={selfForceMuted}
        data-testid="voice-mic-toggle"
        aria-label={selfForceMuted
          ? m.voice_bar_force_muted()
          : voice.micEnabled
            ? m.voice_bar_mic_mute()
            : m.voice_bar_mic_unmute()}
      >
        {#if voice.micEnabled && !selfForceMuted}
          <MicIcon class={iconCls} />
        {:else}
          <MicOffIcon class={iconCls} />
        {/if}
        {#if selfForceMuted}
          <ShieldIcon
            class="stroke-bg-input absolute right-0.5 bottom-0.5 size-3 fill-amber-400 stroke-[2.5]"
            aria-hidden="true"
          />
        {/if}
      </Button>

      <Button
        variant={voice.deafened ? 'destructive' : 'secondary'}
        size="icon-sm"
        class="{btnCls} relative"
        onclick={() => {
          haptikTicken();
          voice.toggleDeafen();
        }}
        disabled={selfForceDeafened}
        data-testid="voice-deafen-toggle"
        aria-label={selfForceDeafened
          ? m.voice_bar_force_deafened()
          : voice.deafened
            ? m.voice_bar_undeafen()
            : m.voice_bar_deafen()}
      >
        {#if voice.deafened}
          <HeadphoneOffIcon class={iconCls} />
        {:else}
          <HeadphonesIcon class={iconCls} />
        {/if}
        {#if selfForceDeafened}
          <ShieldIcon
            class="stroke-bg-input absolute right-0.5 bottom-0.5 size-3 fill-amber-400 stroke-[2.5]"
            aria-hidden="true"
          />
        {/if}
      </Button>

      <Button
        variant="secondary"
        size="icon-sm"
        class="{btnCls} overflow-hidden p-0"
        onclick={zumKanal}
        data-testid="voice-back-to-channel"
        aria-label={aktuellerServer?.name ?? voice.channelName ?? m.voice_bar_label()}
      >
        {#if serverBildUrl}
          <img src={serverBildUrl} alt="" class="size-full rounded-full object-cover" />
        {:else if aktuellerServer?.name}
          <span class="text-base font-bold uppercase">
            {aktuellerServer.name.slice(0, 1)}
          </span>
        {:else}
          <Volume2Icon class={iconCls} />
        {/if}
      </Button>
    </div>
  {/if}
</div>
