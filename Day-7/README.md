# Day-7: Hand-offs and owner approval (human-in-the-loop)

## Task
Make the AI **stop and ask a human** when a decision is risky, and **hand the chat over**
to a human when the AI shouldn't handle it.

## Why a kirana shop needs this
An AI should not decide on its own to give Rs 1,500 of goods on credit, or argue with an
angry customer about spoiled milk. The owner stays in control, and the AI handles the routine 90%.

## Rules
| Situation | What happens |
|---|---|
| Order up to Rs 1000, cash/UPI | Confirmed automatically (status `CONFIRMED`) |
| Order above Rs 1000 | **Paused** until the owner approves |
| Customer wants **udhaar** (credit) | **Paused**. The owner sees current udhaar, udhaar after this order, and the Rs 2000 limit |
| Complaint, bulk order, discount, "talk to the owner" | **Handed off**: the owner sees the recent chat and replies directly |

## How it works (LangGraph `interrupt`)
```python
decision = interrupt({"type": "approval", "bill": ..., "current_udhaar": ...})
# graph pauses here; its state is saved by the checkpointer
...
app.invoke(Command(resume={"approved": True, "note": "OK"}), config)   # continues from the same point
```
- `interrupt()` pauses the graph and returns the payload to the caller in `result["__interrupt__"]`.
- The **checkpointer** saves everything, so the owner can answer minutes later.
- `Command(resume=...)` continues the graph; the value becomes the return value of `interrupt()`.
- Side effects (saving the order, adding udhaar) happen **after** the interrupt, so nothing is saved
  unless the owner says yes.

## The graph (changes from Day-6 in bold)
```mermaid
graph TD
    START([start]) --> understand
    understand -->|order steps| cart_nodes[lookup / add / remove / bill]
    understand -->|confirm_order| confirm_order
    understand -->|shop_info, udhaar, greeting| info_nodes[shop_info / udhaar / small_talk]
    understand -->|complaint, talk_to_owner| handoff
    confirm_order -->|"> Rs 1000 or udhaar"| owner_approval
    confirm_order -->|small cash order| respond
    owner_approval -->|approved / rejected| respond
    cart_nodes --> respond
    info_nodes --> respond
    handoff -->|owner's own reply| END([end])
    respond --> END
```

## How to run
```bash
python Day-7/task.py
```
You play both roles: type as the **customer**, and when the AI pauses, the **owner's phone** panel appears.

## Sample run
```
Customer: 10 kg rice, 5 litre oil and 2 kg dal, write it in my account
Agent: Added! Total Rs 1630, free delivery. Shall I confirm?
Customer: yes. Ravi, 9876543210, 12 Main Road
-------------------- OWNER'S PHONE --------------------
APPROVAL NEEDED: order total Rs 1630 is above Rs 1000 and customer wants udhaar (credit)
Customer: Ravi (9876543210), 12 Main Road | Payment: udhaar
rice 10 kg x Rs 60 = Rs 600.00
sunflower oil 5 litre x Rs 150 = Rs 750.00
toor dal 2 kg x Rs 140 = Rs 280.00
TOTAL: Rs 1630.00
Udhaar now Rs 0 -> after this order Rs 1630 (limit Rs 2000)
Approve? (y/n): y
Note for the customer (optional): Please clear by 5th
-------------------------------------------------------
Agent: Good news Ravi! The owner approved order ORD1003 (Rs 1630) on udhaar. Please clear it by the 5th.

Customer: the milk you sent yesterday was spoiled
-------------------- OWNER'S PHONE --------------------
HAND-OFF (complaint). Customer: {'customer_name': 'Ravi', ...}
Your reply to the customer: Sorry Ravi garu, sending 2 fresh packets now, free.
-------------------------------------------------------
Agent: [Owner] Sorry Ravi garu, sending 2 fresh packets now, free.
```

## What I learned
- `interrupt()` + checkpointer + `Command(resume=...)` = human-in-the-loop in LangGraph.
- Put business rules (limits, credit) in Python, so the AI can't talk its way past them.
- Hand-offs keep customers happy: the AI knows when **not** to answer.
