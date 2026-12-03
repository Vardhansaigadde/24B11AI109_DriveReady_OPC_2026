```mermaid
---
config:
  flowchart:
    curve: linear
---
graph TD;
	__start__([<p>__start__</p>]):::first
	understand(understand)
	lookup(lookup)
	add_to_cart(add_to_cart)
	remove_from_cart(remove_from_cart)
	show_bill(show_bill)
	shop_info(shop_info)
	udhaar(udhaar)
	small_talk(small_talk)
	owner_approval(owner_approval)
	confirm_order(confirm_order)
	handoff(handoff)
	respond(respond)
	__end__([<p>__end__</p>]):::last
	__start__ --> understand;
	add_to_cart --> respond;
	confirm_order -.-> owner_approval;
	confirm_order -.-> respond;
	lookup --> respond;
	owner_approval --> respond;
	remove_from_cart --> respond;
	shop_info --> respond;
	show_bill --> respond;
	small_talk --> respond;
	udhaar --> respond;
	understand -.-> add_to_cart;
	understand -.-> confirm_order;
	understand -.-> handoff;
	understand -.-> lookup;
	understand -.-> remove_from_cart;
	understand -.-> shop_info;
	understand -.-> show_bill;
	understand -.-> small_talk;
	understand -.-> udhaar;
	handoff --> __end__;
	respond --> __end__;
	classDef default fill:#f2f0ff,line-height:1.2
	classDef first fill-opacity:0
	classDef last fill:#bfb6fc

```
