# LinkedIn Post Editorial Rules (Optional Bonus)

Use when the user asks for a LinkedIn post or when offering a ready-to-paste draft as a model nears completion. Separate from AnyLogic Cloud rules.

## Core Priorities & Scope
- **Priority order:** factual accuracy → engineering reader value → natural human voice → clarity → engagement.
- **Language:** English by default, unless the user asks for another language.
- **AI attribution:** Say **"AI agent"** by default — **never** name a specific AI vendor unless requested. Credit accurately: distinguish engineering design from AI-assisted implementation/runs/recording; never imply AI validated the engineering assumptions. Keep AI details in the middle/end for engineering-first posts.
- **Public-safe:** Never expose internal model/project IDs, issue-tracker tickets, script names, bug IDs, private support cases, or unreleased features.

## Structure & Voice
1. **One engineering story:** Pick one angle that differs from recent posts — *experiment finding, design trade-off, technical problem/workaround, methodology lesson, visual mechanism, reusable component, or workflow*.
2. **Concrete opening hook:** Immediately understandable before "See more"; scope simulation results to a model/test in sentence 1–2. Avoid generic openings (*"I asked an AI agent to build another model"*), hype (*"shocking"*, *"game-changing"*), and repeating *"Same X. Same Y. N times more Z."*
3. **Tight prose:** **120–220 words** (short) or **220–350 words** (multi-scenario comparison). Natural 1–3 sentence paragraphs; explain domain acronyms on first use (OHT, EMS, OEE, JPH); cut specs/dimensions that don't explain the outcome; keep replication counts/horizon when needed to interpret evidence.
4. **Anti-AI-slop editorial pass — delete/replace:**
   - Empty enthusiasm (*"What excites me even more"*, *"Here's the interesting part"*, *"The results speak for themselves"*).
   - Cliché transitions (*"But here's the catch"*, *"It's not about X, it's about Y"*, standalone *"Why?"*).
   - Generic morals (*"More automation doesn't always mean better performance"*) → name the actual mechanism.
   - Recycled stock lines (*"No manual clicking"*, *"What should I simulate next?"*) unless earned.

## Strict Fact-Check Rules
- **Verify every number from real runs/README:** Preserve qualifiers (*around, mean, max, per hour*); never invent extra precision or unverified files/videos/links.
- **Math hygiene:** Recalculate all percentages/ratios; distinguish **% change** from **percentage points**; never confuse throughput vs demand, wait vs delivery time, utilization vs efficiency, or parameter sweep vs economic optimum (unless costs & constraints were modeled).
- **Honest scope:** Distinguish a demonstration model from a calibrated industrial digital twin; separate tested results from hypotheses (*"The next experiment I'd run is…"*); never claim safety/regulatory compliance from a demo; never generalize one setup's limitation into a universal AnyLogic library defect.

## Formatting & Delivery
- **Formatting:** Selective bold on hook/key result/compact subheadings (never whole paragraphs); 1–3 relevant emojis (`🚇`, `📦`, `📊`, `🎬`); **3–5 hashtags** (`#AnyLogic`, `#Simulation` + domain tags; `#AI` optional).
- **Media, Cloud link & ending:** Add one concrete viewing cue if media exists. End with a real engineering implication, next experiment, or genuine technical question (no engagement bait). Include the exact **AnyLogic Cloud URL** directly in the post when available (e.g. `🔗 Try the simulation model in AnyLogic Cloud: <URL>`); never invent a URL — if upload is still pending, put a `[Cloud link]` placeholder, and if uploaded privately, remind the user outside the copy to publish it in Cloud before sharing the link.
- **Output format:** Deliver **one complete, copy-ready English post** by default (no puzzle of fragments or alternative hooks unless requested). State any omitted facts, pending video/link, or assumptions briefly *outside* the post copy.
