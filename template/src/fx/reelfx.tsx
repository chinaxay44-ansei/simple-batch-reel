// Shared "reel FX": word-by-word captions and presenter camera (punch-in zoom + grade).
// This file is copied verbatim into every starter (assets/*/src/fx/reelfx.tsx);
// tests/test_reelfx.py checks the copies stay identical. Everything is a pure
// function of the frame number, so renders are deterministic.
import React from "react";
import { interpolate, Easing } from "remotion";

/* ------------------------------------------------------------------ types */

export type WordTiming = { text?: string; startMs: number; endMs: number };

/** Caption fields read by this module (the starters' Caption type is a superset). */
export type FxCaption = {
  text: string;
  startMs: number;
  endMs: number;
  /** Phrases to highlight permanently in the accent colour once spoken. */
  emphasis?: string[];
  /** Optional explicit per-token timings (same order as the rendered tokens). */
  words?: WordTiming[];
};

export type CameraSpec = {
  /** "auto" (default) cuts between two zoom levels at sentence starts while full screen. */
  punch?: "auto" | "off";
  /** Zoom level of the punched-in shot; 1.06–1.2, default 1.12. */
  punchScale?: number;
  /** Extra slow push-in over each held shot (0.03 = +3%); default 0.025. */
  drift?: number;
  /** Minimum seconds between punch cuts; default 2.4. */
  minHold?: number;
  /** Explicit punches (seconds, absolute). When present they replace "auto". */
  punches?: { start: number; end: number; scale: number }[];
  /** Colour treatment on the presenter video; default "clean". */
  grade?: "none" | "clean" | "warm" | "cinematic";
  /** Vignette strength on the full-screen presenter, 0–1; default 0.35. */
  vignette?: number;
};

/* ---------------------------------------------------------------- captions */

type Token = { text: string; startMs: number; emphasis: boolean; lineBreak: boolean };

const CJK = /[぀-ヿ㐀-鿿豈-﫿가-힯฀-๿]/;
const PUNCT_ONLY = /^[\s\p{P}\p{S}]+$/u;

function segmentLine(line: string, lang: string): string[] {
  if (!CJK.test(line)) return line.split(/\s+/).filter(Boolean);
  const Seg = (Intl as unknown as { Segmenter?: typeof Intl.Segmenter }).Segmenter;
  let parts: string[];
  if (Seg) {
    parts = [...new Seg(lang || "zh", { granularity: "word" }).segment(line)].map((s) => s.segment);
  } else {
    parts = line.match(/[㐀-鿿]{1,2}|[^㐀-鿿]+/g) ?? [line];
  }
  // Glue punctuation/whitespace onto the previous token so it never starts a line.
  const out: string[] = [];
  for (const p of parts) {
    if (!p.trim()) continue;
    if (out.length && PUNCT_ONLY.test(p)) out[out.length - 1] += p;
    else out.push(p);
  }
  // Single CJK characters read better merged with a neighbour ("的", "是").
  const merged: string[] = [];
  for (const p of out) {
    const prev = merged[merged.length - 1];
    if (prev && CJK.test(p) && p.replace(/[\p{P}\s]/gu, "").length === 1 && prev.replace(/[\p{P}\s]/gu, "").length < 4)
      merged[merged.length - 1] = prev + p;
    else merged.push(p);
  }
  return merged;
}

const bare = (s: string) => s.replace(/[\s\p{P}\p{S}]/gu, "").toLowerCase();

function isEmphasis(token: string, phrases: string[] | undefined): boolean {
  if (!phrases?.length) return false;
  const t = bare(token);
  if (!t) return false;
  return phrases.some((raw) => {
    const p = bare(raw);
    if (!p) return false;
    if (t === p || t.includes(p)) return true;
    // A token inside a longer emphasised phrase ("财富" in "真财富"); ignore 1-char fragments.
    return t.length >= 2 && p.includes(t);
  });
}

/**
 * Split a caption into display tokens with start times.
 * Priority: caption.words → ASR speech anchors inside the caption window
 * (positional mapping, so translated text follows the real speaking pace) →
 * proportional to character count. Anchor/proportional timing is approximate.
 */
export function captionTokens(c: FxCaption, lang: string, speech?: WordTiming[]): Token[] {
  const lines = c.text.split("\n");
  const raw: { text: string; lineBreak: boolean }[] = [];
  // Emphasis phrases stay atomic so the word segmenter can't split "净资产" into "你的净" + "资产".
  const phrases = [...(c.emphasis ?? [])].filter((e) => e.trim()).sort((x, y) => y.length - x.length);
  const escaped = phrases.map((e) => e.replace(/[.*+?^${}()|[\]\\]/g, "\\$&"));
  const splitter = escaped.length ? new RegExp(`(${escaped.join("|")})`) : null;
  lines.forEach((line, li) => {
    const parts = splitter ? line.split(splitter) : [line];
    const tokens: string[] = [];
    parts.forEach((part, pi) => {
      if (!part) return;
      if (pi % 2 === 1) tokens.push(part);
      else {
        const seg = segmentLine(part, lang);
        // Leading punctuation after a phrase ("财富，") glues onto the phrase token.
        if (tokens.length && seg.length && PUNCT_ONLY.test(seg[0])) tokens[tokens.length - 1] += seg.shift();
        tokens.push(...seg);
      }
    });
    tokens.forEach((text, i) => raw.push({ text, lineBreak: li > 0 && i === 0 }));
  });
  const n = raw.length;
  if (!n) return [];
  const span = Math.max(1, c.endMs - c.startMs);
  let starts: number[];
  if (c.words && c.words.length === n) {
    starts = c.words.map((w) => w.startMs);
  } else {
    const anchors = (speech ?? []).filter((w) => w.startMs >= c.startMs - 40 && w.startMs < c.endMs - 60);
    if (anchors.length >= 2) {
      const m = anchors.length;
      starts = raw.map((_, i) => anchors[Math.min(m - 1, Math.floor((i * m) / n))].startMs);
    } else {
      const weights = raw.map((r) => Math.max(1, bare(r.text).length));
      const total = weights.reduce((a, b) => a + b, 0);
      let acc = 0;
      starts = weights.map((w) => {
        const s = c.startMs + (acc / total) * span * 0.92;
        acc += w;
        return s;
      });
    }
  }
  for (let i = 1; i < n; i++) starts[i] = Math.max(starts[i], starts[i - 1]);
  return raw.map((r, i) => ({
    text: r.text,
    startMs: starts[i],
    emphasis: isEmphasis(r.text, c.emphasis),
    lineBreak: r.lineBreak,
  }));
}

export type CaptionLook = {
  fontFamily: string;
  fontSize: number;
  fontWeight?: number;
  /** Spoken / current word colour. */
  color: string;
  /** Colour of words not yet spoken. */
  upcoming: string;
  /** Emphasis colour (keywords) and active-word colour when no pill is used. */
  accent: string;
  /** If set, the active word sits on a pill of this colour (box style). */
  pill?: string;
  pillText?: string;
  /** Background panel behind the whole caption (box style). */
  panel?: string;
  textShadow?: string;
  /** Text stroke (outline) for over-video legibility, e.g. "10px #000". */
  stroke?: string;
  lineHeight?: number;
  letterSpacing?: string | number;
  maxWidth?: number;
};

const ease = Easing.bezier(0.16, 1, 0.3, 1);
const clamp = { extrapolateLeft: "clamp" as const, extrapolateRight: "clamp" as const };

/** Renders one caption with word-by-word reveal; place inside an absolutely positioned wrapper. */
export const WordCaption: React.FC<{
  caption: FxCaption;
  timeMs: number;
  fps: number;
  dir: "ltr" | "rtl";
  lang: string;
  look: CaptionLook;
  speech?: WordTiming[];
}> = ({ caption, timeMs, fps, dir, lang, look, speech }) => {
  const tokens = React.useMemo(() => captionTokens(caption, lang, speech), [caption, lang, speech]);
  const frameMs = 1000 / fps;
  let active = -1;
  tokens.forEach((t, i) => {
    if (timeMs >= t.startMs) active = i;
  });
  const enter = interpolate(timeMs, [caption.startMs, caption.startMs + 5 * frameMs], [0, 1], { ...clamp, easing: ease });
  const cjk = CJK.test(caption.text);
  return (
    <div
      dir={dir}
      lang={lang}
      style={{
        fontFamily: look.fontFamily,
        fontSize: look.fontSize,
        fontWeight: look.fontWeight ?? 800,
        lineHeight: look.lineHeight ?? 1.32,
        letterSpacing: look.letterSpacing ?? (dir === "rtl" ? 0 : cjk ? "0.02em" : "0.01em"),
        textAlign: "center",
        maxWidth: look.maxWidth ?? 860,
        background: look.panel,
        borderRadius: look.panel ? 18 : 0,
        padding: look.panel ? "14px 26px 20px" : 0,
        opacity: enter,
        transform: `translateY(${(1 - enter) * 14}px) scale(${0.96 + 0.04 * enter})`,
        transformOrigin: "50% 100%",
      }}
    >
      {tokens.map((t, i) => {
        const spoken = i <= active;
        const isActive = i === active;
        const local = timeMs - t.startMs;
        const pop = spoken ? interpolate(local, [0, 4 * frameMs], [0, 1], { ...clamp, easing: ease }) : 0;
        // Active word pops to 1.12 and relaxes to 1.0 (or 1.06 for emphasis) over ~10 frames.
        const settle = interpolate(local, [4 * frameMs, 12 * frameMs], [0, 1], clamp);
        const rest = t.emphasis ? 1.06 : 1;
        const scale = spoken ? 1.12 + (rest - 1.12) * settle : 1;
        const usePill = Boolean(look.pill) && isActive;
        const color = usePill
          ? (look.pillText ?? look.color)
          : t.emphasis && spoken
            ? look.accent
            : isActive && !look.pill
              ? look.accent
              : spoken
                ? look.color
                : look.upcoming;
        return (
          <React.Fragment key={i}>
            {t.lineBreak && <br />}
            <span
              style={{
                display: "inline-block",
                position: "relative",
                // CJK has no word spaces: keep tokens touching. The pill is painted with a
                // box-shadow spread so it never changes line layout.
                margin: cjk ? 0 : "0 0.14em",
                borderRadius: "0.18em",
                color,
                background: usePill ? look.pill : "transparent",
                boxShadow: usePill ? `0 0 0 ${cjk ? 0.07 : 0.12}em ${look.pill}` : "none",
                // Neighbouring glyphs paint above the pill edge so touching CJK characters stay whole.
                zIndex: isActive ? 0 : 1,
                opacity: spoken ? 0.75 + 0.25 * pop : 1,
                transform: `scale(${scale})`,
                textShadow: usePill ? "none" : look.textShadow,
                WebkitTextStroke: look.stroke && !usePill ? look.stroke : undefined,
                paintOrder: "stroke fill",
              }}
            >
              {t.text}
            </span>
          </React.Fragment>
        );
      })}
    </div>
  );
};

/* ------------------------------------------------------------------ camera */

export type CameraInput = {
  fps: number;
  /** Frames [start, end) where the presenter is full screen and stable. */
  fullRuns: { start: number; end: number }[];
  /** Candidate cut times in ms (normally caption starts). */
  cueMs: number[];
  camera?: CameraSpec;
};

type Shot = { start: number; end: number; base: number };

/** Precompute punch shots (frame ranges with a base zoom). Call once via useMemo. */
export function planCamera({ fps, fullRuns, cueMs, camera }: CameraInput): Shot[] {
  const c = camera ?? {};
  if (c.punches?.length) {
    return c.punches
      .map((p) => ({ start: Math.round(p.start * fps), end: Math.round(p.end * fps), base: p.scale }))
      .sort((a, b) => a.start - b.start);
  }
  if (c.punch === "off") return fullRuns.map((r) => ({ ...r, base: 1 }));
  const scale = Math.min(1.25, Math.max(1.03, c.punchScale ?? 1.12));
  const minHold = Math.round((c.minHold ?? 2.4) * fps);
  const shots: Shot[] = [];
  for (const run of fullRuns) {
    const cuts = [run.start];
    for (const ms of cueMs) {
      const f = Math.round((ms / 1000) * fps);
      if (f - cuts[cuts.length - 1] >= minHold && run.end - f >= minHold) cuts.push(f);
    }
    cuts.forEach((s, i) => shots.push({ start: s, end: cuts[i + 1] ?? run.end, base: i % 2 ? scale : 1 }));
  }
  return shots;
}

/** Zoom factor at a frame (≥ 1). Hard cut between bases, slow eased push-in within a shot. */
export function cameraScale(shots: Shot[], frame: number, camera?: CameraSpec): number {
  const shot = shots.find((s) => frame >= s.start && frame < s.end);
  if (!shot) return 1;
  const drift = camera?.drift ?? 0.025;
  const k = interpolate(frame, [shot.start, shot.end], [0, 1], { ...clamp, easing: Easing.inOut(Easing.sin) });
  return Math.max(1, shot.base * (1 + drift * k));
}

export function gradeFilter(camera?: CameraSpec): string | undefined {
  switch (camera?.grade ?? "clean") {
    case "none":
      return undefined;
    case "warm":
      return "contrast(1.07) saturate(1.12) sepia(0.07) brightness(1.01)";
    case "cinematic":
      return "contrast(1.12) saturate(0.9) brightness(0.97)";
    default:
      return "contrast(1.06) saturate(1.08) brightness(1.01)";
  }
}

/** Vignette overlay for the full-screen presenter; `amount` fades it with the layout. */
export const Vignette: React.FC<{ camera?: CameraSpec; amount: number }> = ({ camera, amount }) => {
  const v = Math.max(0, Math.min(1, camera?.vignette ?? 0.35)) * amount;
  if (v <= 0.01) return null;
  return (
    <div
      style={{
        position: "absolute",
        inset: 0,
        pointerEvents: "none",
        background: `radial-gradient(120% 85% at 50% 40%, transparent 55%, rgba(0,0,0,${v}) 100%)`,
      }}
    />
  );
};

/** Frames where a mode predicate holds, as merged [start,end) runs. */
export function runsWhere(totalFrames: number, isFull: (frame: number) => boolean): { start: number; end: number }[] {
  const runs: { start: number; end: number }[] = [];
  let start = -1;
  for (let f = 0; f <= totalFrames; f++) {
    const on = f < totalFrames && isFull(f);
    if (on && start < 0) start = f;
    if (!on && start >= 0) {
      runs.push({ start, end: f });
      start = -1;
    }
  }
  return runs;
}

/* ------------------------------------------------------------------- music */

export type MusicSpec = {
  /** public/ relative audio file (Pixabay Music / Mixkit, licence recorded in sources.json). */
  src: string;
  /** Level while nobody speaks, 0–1; default 0.22. */
  volume?: number;
  /** Multiplier while the voice is active; default 0.32 (≈ −10 dB under speech). */
  duck?: number;
  /** Fade in / out seconds; defaults 0.6 / 1.2. */
  fadeIn?: number;
  fadeOut?: number;
  /** Skip the track's intro (seconds). */
  trimBefore?: number;
  /** Loop if the track is shorter than the reel; default true. */
  loop?: boolean;
};

type Span = { start: number; end: number };

/** Voice-active spans in ms from word timings (fallback: caption spans), padded and merged. */
export function voiceSpans(speech: WordTiming[] | undefined, captions: { startMs: number; endMs: number }[]): Span[] {
  const src = speech?.length ? speech : captions;
  const spans = src
    .map((w) => ({ start: w.startMs - 120, end: w.endMs + 300 }))
    .sort((a, b) => a.start - b.start);
  const merged: Span[] = [];
  for (const s of spans) {
    const last = merged[merged.length - 1];
    if (last && s.start - last.end < 450) last.end = Math.max(last.end, s.end);
    else merged.push({ ...s });
  }
  return merged;
}

/** Music gain at a frame: ducked under the voice with ~250ms ramps, faded at both ends. */
export function musicVolume(frame: number, fps: number, totalFrames: number, spans: Span[], m: MusicSpec): number {
  const base = Math.max(0, Math.min(1, m.volume ?? 0.22));
  const duck = Math.max(0, Math.min(1, m.duck ?? 0.32));
  const ms = (frame / fps) * 1000;
  const ramp = 250;
  let voice = 0;
  for (const s of spans) {
    if (ms < s.start - ramp) break;
    const v = ms < s.start ? 1 - (s.start - ms) / ramp : ms <= s.end ? 1 : 1 - (ms - s.end) / ramp;
    voice = Math.max(voice, Math.max(0, Math.min(1, v)));
  }
  const level = base * (1 - (1 - duck) * voice);
  const fin = interpolate(frame, [0, Math.max(1, (m.fadeIn ?? 0.6) * fps)], [0, 1], clamp);
  const fout = interpolate(frame, [totalFrames - Math.max(1, (m.fadeOut ?? 1.2) * fps), totalFrames], [1, 0], clamp);
  return level * fin * fout;
}

/* -------------------------------------------------------------- ken burns */

function hash(s: string): number {
  let h = 2166136261;
  for (let i = 0; i < s.length; i++) h = Math.imul(h ^ s.charCodeAt(i), 16777619);
  return h >>> 0;
}

/**
 * Slow deterministic push-in + drift for still images (Ken Burns), so no picture sits frozen.
 * `seed` (e.g. the image path) picks the drift direction; returns a CSS transform for an
 * element that fills an overflow:hidden box.
 */
export function kenBurns(localFrame: number, fps: number, seed: string, opts?: { zoom?: number; seconds?: number }): string {
  const zoom = opts?.zoom ?? 0.08;
  const k = interpolate(localFrame, [0, (opts?.seconds ?? 6) * fps], [0, 1], { ...clamp, easing: Easing.out(Easing.sin) });
  const h = hash(seed);
  const angle = ((h % 360) * Math.PI) / 180;
  const pan = 2.2 * k; // percent of the box
  const zoomIn = h % 3 !== 0; // two thirds push in, one third pull out
  const s = zoomIn ? 1.02 + zoom * k : 1.02 + zoom * (1 - k);
  return `scale(${s}) translate(${(Math.cos(angle) * pan).toFixed(3)}%, ${(Math.sin(angle) * pan).toFixed(3)}%)`;
}
