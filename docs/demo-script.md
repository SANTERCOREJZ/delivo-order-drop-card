# Demo Day script

8 December 2026 · Case 11 · Team 8 · 7:30 of talk, 3:00 of questions, in English.

Slides: `demo-11-team8.pdf`. Backup for the live part: `video-11-team8.mp4` (same three inputs, same build).

## Before we go on

1. `python3 run.py` in the repository. Wait for "Ready"; the browser opens `http://127.0.0.1:8011`.
2. On the start page press **Clear the log and the queue** so the City manager tab is empty.
3. Open **Desk** and leave it on the **Card** tab with both input fields empty. Browser at 100% zoom, full screen.
4. Keep the video open in a second window, paused at 0:00. If the laptop or the projector fails, play the video and talk over it.

## Timing

| Time | Slide | Who | What is said |
|---|---|---|---|
| 0:00 | 1 | Alexander | Client, what is wrong, what we built (the three lines on the slide, 30 seconds). |
| 0:30 | 2 | Alexander | 3,690 tickets, 1,400 escalations and $30,000 a month, churn 2.1% to 3.2%, and 96% of escalations ending in one of six causes. Read the macro and the ticket. |
| 1:05 | 3 | Alexander | The card in one picture: one number, one reason, one place to look, numbers that match the payout, and "This isn't it". Three kinds of answer: 25 / 72 / 3. |
| 1:40 | 4, then the desk | Artem | Live demo, three cases (below). |
| 4:25 | 5 | Georgy | Same metric twice: 89.6% on the frozen test set (60 of 67), 86.2% in the pilot (75 of 87). Bar 80%. Say the one-line pilot description. |
| 5:10 | 6 | Georgy | Contacts −41% against control (interval −19% to −56%). Money: $8,798 + $2,129 − $3,334 = $7,593 a month; build back in 4.6 months. Main assumption and the weak case. |
| 5:55 | 7 | Georgy | 3.5 of 5 from 58 owners; "Makes sense" 67% on one-reason cards, 48% on lists. Read the complaint. |
| 6:30 | 8 | Alexander | Three steps with dates and the number that shows each worked. Main risk. |
| 7:20 | | | Stop. Ten seconds of reserve. |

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

If a step fails on stage: say "the video shows the same run", switch to the video at the matching case (0:09 typical, 0:31 hard, 0:57 failure) and keep talking. The video is 1:42 long and has captions, no voice.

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
