# Demo Day script

8 December 2026 · Case 11 · Team 8 · 7:30 of talk, 3:00 of questions, in English.

Slides: `demo-11-team8.pdf` (run from the auditorium computer). Backup for the live part: `video-11-team8.mp4` (1:42, same three inputs, same build, with both English voiceover and captions).

## Before we go on

1. `python3 run.py` in the repository. Wait for "Ready"; the browser opens `http://127.0.0.1:8011`.
2. On the start page press **Clear the log and the queue** so the City manager tab and Log are empty.
3. Open **Desk** (`/desk`) and leave it on the **Card** tab with both input fields empty. Turn on Do Not Disturb (no notifications/chats). Set browser zoom to **125%–150%** (check on the projector so all 3 columns fit cleanly without clipping the phone preview).
4. Team roles on stage: **Alexander** = Context, Roadmap, and timekeeper on Blocks 2–3; **Artem** = Live demo driver and the only person who asks to play the backup video on the 10-second rule; **Georgy** = Results and clicker hand-off while Artem unplugs the laptop.

## Timing (target 7:05, 25 s buffer before hard stop at 7:30)

| Time | Slide | Who | What is said |
|---|---|---|---|
| 0:00 | 1 | Alexander | Client, what is wrong, what we built — zero introductions, all three facts in 30 seconds. |
| 0:30 | 2 | Alexander | 3,690 tickets (41%), 1,400 escalations ($30,000, 700 h), churn 2.1% → 3.2%, 96% known causes. Contrast macro M-01 with Brass Chopsticks ticket. Dashboards failed (12% stats, 4% PDF). |
| 1:00 | 3 | Alexander | The card in one picture: one number, one reason (fixed Legal sentences), one place to look, payout match, "This isn't it". Three modes: 25 / 72 / 3. *(Artem moves to HDMI cable at 1:15.)* |
| 1:30 | 4 → Desk | Artem | While plugging HDMI, introduce Slide 4 (3 frozen test-set rows, offline `python3 run.py`). Live demo on laptop: typical (40s), hard (40s), failure + hand-off + log (55s). |
| 4:00 | 5 | Georgy | Same metric twice: 20 s on frozen test set (89.6%, 60/67 vs 80% bar, 979/979 payouts), 25 s on pilot (86.2%, 75/87 in Jorvale, 4 weeks, 532 partners, 373 cards; explain 3.3-pt gap via CV 84.5%). |
| 4:45 | 6 | Georgy | Contacts −41% vs control (−19% to −56%, go-level −30%), manager hours −45% (27 → 17 min). One-line math: $8,798 + $2,129 − $3,334 = +$7,593/mo (payback 4.6 mo). Main assumption + weak case (+$1,485/mo). |
| 5:25 | 7 | Georgy | 3.5/5 from 58 owners; "Makes sense" 67% one-reason vs 48% lists. Read the noodle-bar complaint and state what we changed / are fixing (sorted most-likely-first, 6 checks attached for manager, "which one first" in Step 2). |
| 6:05 | 8 | Alexander | Three dated steps with targets (Jan: 4 cities ≥30% down; Mar: 35% one-reason at ≥80%; Jun: all 30 cities, churn −0.3 pts). Main risk & stop rule (under −15% → keep desk internal). |
| 7:05 | | | Stop. 25 seconds of reserve for cable switch and pacing. |

## Live demo: exact inputs

All three restaurants are rows of `testset/test_set.csv`. Type the id and the date; do not use the shortcut buttons, so the room sees the input.

### 1 · Typical (45 seconds)

- Type `R27129` and `2026-06-20`, press **Build card**.
- Say: "Black Pepper Grill House, a burger place. Orders are down 40%. The desk runs the six checks a city manager runs by hand. One fires: the rating went below 4.5 on 25 May."
- Point at the phone on the right: "This is what the owner gets. The reason, and one place to look: all three of the low reviews mention smaller portions."
- Press **Compare with what the city manager found**: "The city manager answered this ticket after four days. Same reason."

### 2 · Hard (50 seconds)

- Type `r-31964 ` exactly like that, lower case, with the hyphen and a trailing space, and `2026-05-12`. Press **Build card**.
- Say: "The id the way an owner types it. Morning Greens, orders down 35%. Three checks fire in the same week: delivery got 12 minutes slower, prices went up, and the whole city was down 8%."
- Point at the decision box: "The strongest reason has 71% of the points. Our bar is 82%. So the card does not guess. It lists the three changes, most likely first."
- Press **Compare…**: "The city manager picked delivery time. First on our list. This is the most common card: 72% of cases."

### 3 · Failure (70 seconds)

- Type `R39228` and `2026-06-20`, press **Build card**.
- Say: "Brass Chopsticks. Orders down by half. The card is confident: rating, 98% of the points."
- Press **Compare with what the city manager found**: "And it is wrong. The city manager found a new competitor nearby. Here is what happens next."
- In the phone preview press **This isn't it**. Read the message aloud: "Sent to your city manager with this card attached. You will get a reply within 2 working days."
- Open the **City manager** tab: "The case is here with the six checks attached, so nothing is looked up again."
- Choose **New competitor nearby**, type a short note ("New noodle bar two streets away"), press **Send answer**.
- Open the **Log** tab: "The owner's answer, the hand-off and the manager's finding are recorded. This card counts against the 80% bar. A new place two streets away is not in our data yet; that is step 2 of the roadmap."

If a step fails on stage (10-second rule): wait at most 10 seconds while saying what the screen should show, then Artem asks the chair to play `video-11-team8.mp4`. The video is 1:42 long and has both English voiceover and captions (0:09 typical, 0:32 hard, 0:58 failure). After the video, continue directly with Block 3 (Georgy trims ~10 s from Slide 5 to stay inside 7:30).

## Questions: the answer first

| Question | Answer |
|---|---|
| Did the pilot meet the go level? | Yes. −41% against control; the level was −30%. The interval reaches −19%. |
| Is the pilot real? | It is simulated; the course has no live client. The generator, its seed and the log are in `pilot/`. The test-set numbers are real runs on the case data. |
| How often does the card give one reason? | 23% of pilot cards, 25% in the test. |
| Why so few? | With a lower bar it names 68% and agrees in 76%. Under 80% the pitch says stop. |
| Is there a language model? | No. Six rules, a frozen points table, fixed sentences. |
| Does it show how ranking works? | No. Only the four factors Delivo states in public. |
| What does it cost? | $3,334 a month to run, $35,000 to build. |
| Did churn fall? | Unknown. One city for four weeks is about 17 leavers. Step 3 measures it. |
| Can we reproduce 89.6%? | Yes. `python3 evaluate.py`, 15 seconds, no installs. |
| Was the test set used for tuning? | No. Split by date; rules, points and the bar were committed before the one scoring run. |
| What does the card miss most? | A new competitor: 18 of 22 such test cases end as a list. |
| Weekly use is 11%, the case asks for 40%. | Not met. A drop card appears only when orders fall, so it cannot reach 40% alone. |
| What if the next cities show under −15%? | We stop the rollout and keep the desk for support. |
