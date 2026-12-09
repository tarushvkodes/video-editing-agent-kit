---
name: ui-smell-audit
description: Audit and strip LLM UI smells before shipping any product interface, dashboard, form, landing page, or component. Catches context leakage in copy, monospace eyebrows, fake pulsing telemetry, purple-aurora and oatmeal-serif clichés, fingernail/nested cards, UI chrome emojis, and performative marketing copy.
---

# UI Smell Audit (Motivated UI Craft)

> **Core rule:** Every visual flourish, badge, border, animation, and string must orient the user, communicate state, or guide action. **If a design choice only exists to announce that the creator knew how to make it, delete it.**

Run this audit whenever you build, edit, or review user-facing product UI (web, desktop, or mobile). It complements `juice` / `impeccable` by targeting the recurring LLM tells—especially **copy leakage, fake telemetry, and unmotivated chrome**—that slip past pure layout checks.

## Step 1: Run the mechanical check first

```bash
node ~/.t3/bin/lint-ui-smells.mjs --diff          # changed UI files vs HEAD
node ~/.t3/bin/lint-ui-smells.mjs path/to/ui      # explicit file or directory
```

Fix every real finding. If a flagged element is genuinely motivated by an explicit brand spec or live state (e.g., an active upload/sync indicator or a status page), document why inline with `// ui-smell-ok: <reason>` (or `{/* ui-smell-ok: <reason> */}` / `/* ui-smell-ok: <reason> */`).

## Step 2: Human-eye audit (the 8 smells)

Static regex catches loud tells; your job is to audit every screen and string through the **end user's eyes**.

### 1. Monospace eyebrows & tactical furniture
- **Smell:** Tiny uppercase tracked monospace kickers stamped above headings or cards: `01 — FUNCTION, NOT FORM // ACTIVE | 37 UNITS`, `// 02 — CONFIGURATION MODULE`, `// SYSTEM STATUS`.
- **Fix:** Delete the eyebrow. Let the heading (`Project Settings`) speak for itself. Reserve monospace for code, IDs, terminal output, and tabular measurements.

### 2. Context leakage in copy, headers, and controls
- **Smell:** The UI explains its own stack, prompt constraints, executive brief, server queue, or database schema to the end user:
  - *"Built with Hugo. Written from Neovim."* / *"100% Client-Side WebAssembly Processing."*
  - *"All files processed locally in your browser for privacy."* (when unasked on an internal utility)
  - *"One campus. One app."* (leaking the project brief)
  - *"Real services, no mocks."* (leaking test/prompt instructions)
  - *"Your upload is in the queue."* / *"Not processed yet."* (server state instead of user state)
  - `[Save 3 contacts as known people]` (database enum `relation: known` turned into button copy)
- **Fix:** Audit every user-facing string. Ask: *does the user trying to finish their task need to read this?* Rewrite in the user's own domain language, or delete it.

### 3. Pulsing badges & fake telemetry
- **Smell:** Pulsing green/blue dots or pills for perpetual normal states (`ACTIVE` on a logged-in profile, `VERIFIED` beside an internal logo, `LIVE`, `SYNCED`, `SYSTEM READY`, `ALL SYSTEMS OPERATIONAL` on static screens).
- **Fix:** Badges communicate **exceptional or changing states** (`Offline`, `Sync failed`, `Syncing 3 items`). If normal is the default, show nothing. Never animate a dot unless a real in-flight process is running.

### 4. Generic purple / aurora monoculture
- **Smell:** Unprovoked `#6366f1` / `#8b5cf6` indigo-to-violet gradients, 135° diagonal gradients on buttons, and giant blurred purple/cyan ambient background orbs.
- **Fix:** Ground surfaces in high-contrast neutrals with one deliberate product accent color. Prefer flat, confident solid colors over decorative gradients.

### 5. "Fingernail" cards, fat left stripes & card inception
- **Smell:** Thick colored left accent borders (`border-l-4`) on rounded cards, decorative tabs sticking off card edges, cards nested inside cards, or identical `border rounded-xl p-4 shadow-sm` boxes arranged in a uniform 3-column grid.
- **Fix:** Use whitespace, divider rules, and typographic contrast to separate sections. Give the primary workspace visual dominance and keep secondary details compact.

### 6. Emoji & icon over-decoration
- **Smell:** Emojis prefixing headings, nav links, buttons, or bullets (`🚀 Fast Performance`, `✨ Smart Workflows`, `💡 Pro Tip`).
- **Fix:** Ban emojis in UI chrome. Use a single-weight icon library (Lucide, Phosphor, SF Symbols, Heroicons) only where an icon aids scannability.

### 7. Performative marketing copy & obvious captions
- **Smell:**
  - Startup hype verbs/adjectives: *Elevate, Supercharge, Unleash, Streamline, Empower, Unlock, Transform, Seamless, Cutting-edge, Next-generation*.
  - Stock AI frames: *"It's not just a dashboard — it's your command center."*
  - Login screens packed with slogans (*"YOUR LANGUAGE SPACE — Thoughtful practice. Your pace. Your progress."*).
  - Obvious or tautological captions explaining what the UI clearly already shows (or what it *isn't* doing): *"Product mix, sorted by revenue"* above a table sorted descending by revenue.
  - Redundant button hints that repeat the button: `[Add a reference]` *"Add a reference to something whose value you know, then type its value."*
  - Disabled buttons labeled with instructions: `[Select items to import]`.
- **Fix:** Write literal, humble, task-focused copy:
  - Bad: *"Supercharge your team's velocity with next-generation issue tracking."* -> Good: *"Assign bugs, track progress, and ship updates."*
  - Bad: *"Welcome back, Alex! ✨ Ready to unleash today's potential?"* -> Good: *"Projects"* or *"Open Tasks"*.
  - Bad: `[Add a reference]` + explanatory sentence -> Good: `[Add a known value]` with no sentence.

### 8. The second-order "tasteful AI" trap
- **Smell:** Over-correcting from purple Tailwind slop into the identical indie-hacker template: warm oatmeal/cream background (`#FBF9F5`) + high-contrast editorial serif (`Fraunces`, `Playfair Display`, `Cormorant`) + `JetBrains Mono` + terracotta/clay/sage accents + `//` headings.
- **Fix:** Match the design language to the actual medium, audience, and existing product tokens. An enterprise ledger or developer utility should look like what it is, not a boutique apothecary brochure.

## Step 3: Quick ship checklist

| Check | Pass | Fail |
|---|---|---|
| Motivation | Every border, badge, gradient, and animation signals state or hierarchy | Added because "it looked too plain" |
| Eyebrows | No decorative numbering or `//` kickers | `01 // OVERVIEW` above an H2 |
| Telemetry | Badges appear only for non-default or active in-flight states | Pulsing green dot on static `ACTIVE` |
| Leakage | Copy speaks the user's task, never the stack, prompt, queue, or DB schema | *"Processed locally in WebAssembly"* / *"in the queue"* |
| Copy voice | Literal, concrete nouns and verbs; no obvious captions | *Supercharge, Unleash, Elevate*; *"It's not just X — it's Y"* |
| Containers | Whitespace and type scale create hierarchy | Nested bordered cards or thick left accent stripes |
| Iconography | Consistent icon set where useful; zero chrome emojis | `🚀`, `✨`, `💡` in headings or buttons |
| Restraint | Palette and type fit the product domain | Default purple aurora OR default oatmeal + Fraunces + terracotta |

## Precedence
- An explicit user request or an existing product's committed design system (`DESIGN.md`, brand tokens) overrides any default heuristic here. Never restyle an intentional brand element just to satisfy a checklist; strip only unmotivated LLM habits.
