# Content-Anchored Timeline Design & Invariant Guarantees

## 1. The Core Problem: Clock-Time Drift vs. Content Anchoring

In traditional timeline-based video editing (e.g., Premiere, Final Cut, DaVinci Resolve), clips, captions, mutes, and effects are anchored to absolute wall-clock timestamps ($t_{\text{clock}}$). In a multi-turn conversational editing workflow, a human creator issues sequential instructions such as:

1. *"Add a caption 'Welcome!' when I say welcome to the channel"* (spoken at $t = \text{0:42}$)
2. *"Cut the first 30 seconds"*
3. *"Speed up from 1:00 to 1:30 by 2x"*
4. *"Actually, put the intro back"*
5. *"Undo"*

If edits are recorded using clock time:
- Step 1 sets the caption at $t = \text{0:42}$.
- Step 2 removes $[0, 30\text{s}]$. The caption at $t = \text{0:42}$ now lands on whatever was originally spoken at $t = \text{1:12}$, completely detached from the speaker's words.
- Re-ordering or restoring sections compound these temporal shifts, leading to silent, cumulative desynchronization.

**The Golden Rule of IncuBrix**:
> *Edits belong to content, not to a clock position.*

---

## 2. Canonical Data Architecture

To enforce content anchoring, the IncuBrix timeline format separates the **canonical media stream** from **presentation projection**:

```
[Raw Audio/Video Media (Immutable)]
                │
                ▼ (Intake: VFR->CFR Normalization + Faster-Whisper + VAD)
[Canonical Word Stream: Tokens w_0 ... w_n]  <─── Immutable anchors: {id, word, orig_start, orig_end, speaker}
                ▲
                │ Anchor References (e.g., start_token_id="w_0042", end_token_id="w_0045")
[Effects & Overlays (Captions, Mutes, Bleeps)]
                ▲
                │ Content Slices
[Active Segments: S_0 ... S_m] (source_start, source_end, speed)
```

### 2.1 Tokens (Immutable Content Stream)
Every spoken word is assigned a persistent, immutable token ID at intake:
- `id`: unique identifier (e.g., `w_0042`)
- `word`: transcribed text (`"welcome"`)
- `orig_start`, `orig_end`: source media time in seconds
- `speaker`: speaker label (`spk_0`, `spk_1`)
- `confidence`: float $[0.0, 1.0]$
- `is_filler`: boolean flag for discourse fillers

### 2.2 Segment Projection (Presentation Mapping)
The visible/audible video is a sequence of **Segments** referencing source slices:
- Each segment $S_k$ has `[source_start, source_end, speed]`.
- The presentation duration of $S_k$ is:
  $$\Delta t_{\text{presentation}}(S_k) = \frac{\text{source\_end} - \text{source\_start}}{\text{speed}}$$
- Total presentation timeline duration is:
  $$T_{\text{presentation}} = \sum_{k} \Delta t_{\text{presentation}}(S_k)$$

### 2.3 Dynamic Coordinate Translation
The engine deterministically converts between presentation time and original source time on the fly:

1. **`original_to_current_time(orig_t)`**:
   Iterates through segments. If $S_k.\text{source\_start} \le \text{orig\_t} \le S_k.\text{source\_end}$:
   $$t_{\text{current}} = \sum_{j < k} \text{duration}(S_j) + \frac{\text{orig\_t} - S_k.\text{source\_start}}{S_k.\text{speed}}$$
   If `orig_t` falls into a cut region, it returns `None`.

2. **`current_to_original_time(curr_t)`**:
   Traverses segments accumulating duration until the target segment $S_k$ containing $t_{\text{current}}$ is found:
   $$\text{orig\_t} = S_k.\text{source\_start} + (t_{\text{current}} - t_{\text{accumulated}}) \times S_k.\text{speed}$$

---

## 3. Event-Log Replay with Tombstones (The Reversibility Guarantee)

Instead of maintaining fragile inverse deltas (which drift when operations compound), IncuBrix uses an **Append-Only Event Ledger with Tombstones**:

1. **Operations**: Cuts, speed changes, captions, and mutes are appended as discrete events:
   $$\text{History} = [Op_1, Op_2, \dots, Op_N], \quad \text{where } Op_i = \{\text{op\_id}, \text{type}, \text{params}, \text{active: bool}\}$$
2. **Selective Restore ("Put the intro back")**:
   - Locates the prior cut operation $Op_{\text{cut}}$ in the history.
   - Flips its tombstone: $Op_{\text{cut}}.\text{active} = \text{False}$.
   - Appends a `restore` operation recording the audit trail.
   - Deterministically replays all active operations over the raw token stream.
   - **Result**: The intro re-appears, any subsequent speed changes or unrelated cuts remain applied, and any captions bound to words in the intro automatically re-emerge at their exact spoken positions.
3. **Linear Undo**:
   - Deactivates the most recent active operation in history and pushes it to the redo stack. Replaying reconstructs the prior state with zero state corruption.

---

## 4. Invariant Rules for Complex Hard Cases

| Hard Case | Invariant Rule Enforced |
| :--- | :--- |
| **Silence Snapping** | All cut endpoints snap outward to the nearest VAD silence gap, ensuring words are never clipped mid-phoneme (0 words clipped across 20 cuts). |
| **Partial Caption Cuts** | If a phrase under a caption is partially cut, the caption is trimmed to remaining tokens; if all tokens are cut, the caption is deactivated and the user is explicitly informed in the response summary. |
| **Caption Speedup Floor** | When a section is sped up (e.g. 2x, 3x), any active caption enforces a minimum display floor of $\ge 0.7\text{s}$ to ensure visual readability. |
| **Deliberate Pauses** | Silence gaps $\ge 0.3\text{s}$ following sentence-ending punctuation (`.`, `!`, `?`) are marked `is_deliberate=True` and protected during bulk silence removal. |
| **VFR Normalization** | Variable Frame Rate footage is detected and normalized to Constant Frame Rate 30fps CFR / 48kHz audio at intake, guaranteeing $\le 1$ frame A/V synchronization across complex FFmpeg filtergraphs. |

---

## 5. Timeline Schema Specification
The complete JSON Schema defining this data structure is maintained at `timeline.schema.json` and validated with JSON Schema Draft 2020-12.
