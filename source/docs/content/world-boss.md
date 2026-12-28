# World Boss

**Location:** {{ npc_where("World Boss") }}

Every monster killed on the server adds **1 soul** to a shared counter. When it reaches
**75,000 souls**, any player of **Base Level 275** can summon the World Boss at the World Boss NPC.

{% set wb = "npc/miracle/wb_new(non-regen).txt" %}
{% set per = scalar(wb, "soul_per_dmg", "World Boss") %}
{% set w = arrays(wb, "World Boss") %}
{% set arl = scalar(wb, "wb_allreflect_lv", "World Boss") %}
1. The boss appears on a **random field map**, guarded by **guardians**. Each living guardian lets the boss
   keep one of its skills. Kill guardians to strip the skills away (they are marked in red on the minimap).
2. The gate opens 5 minutes after the summon. Enter through the World Boss NPC (maximum 100 players,
   [one character per computer](../guide/fair-play.md)).
3. The boss leaves after **1 hour** if it is not defeated.

## The fight

- **Damage reduction:** the boss takes only **0.001%** of your damage (it is the toughest monster on the
  server), plus another **-10%** from its Relieve barrier. It also has high DEF and MDEF, so physical and magic
  builds are cut about the same. Expect big numbers to turn into small ones: bring the whole server!
- **All Reflect:** the boss raises a barrier that sends the next **{{ arl * 10 }} hits** of **any** kind
  (melee, ranged, magic or other) straight back to the attacker at **full damage**. The boss takes nothing from
  those hits. Hits under **{{ "{:,}".format(scalar(wb, "wb_allreflect_min", "World Boss")) }} damage** pass
  through normally and do not use up the barrier. It lasts up to 30 seconds. Kill its guardian to turn it off.
- **It hunts you:** every few seconds the boss checks who dealt it the most damage since its last check and goes
  after that player. If they are far away it **leaps** right next to them, and its big single-target skills are
  aimed at them. You get a red "hunting YOU" message when you are its target, so stay close to your healers.
- It uses a skill every 3 seconds and hits harder than its base stats.
- At **50% HP** it becomes **Enraged**: more damage and skills come faster.
- At **25% HP** it goes **Berserk**: even more damage and skills twice as fast.

**Skills its guardians protect** (kill guardians to take them away, one skill per guardian):

- **All Reflect** (new, see above)
- **Piety** and **Mediale Votum**
- **Earthquake**, **Comet**, **Massive F Blaster** and **Shadow Crow**

**Always active:**

- Energy Coat and Water Barrier, and immunity to **one random element** that switches every 30 seconds
- **Max Pain:** every 30 seconds the boss raises Max Pain for 10 seconds. Every hit you land during it is fired
  back at **you and everyone around you** at the hit's full damage. Watch for it and stop your big attacks!
- Defender (less ranged damage), Auto Guard, Assumptio and self-heal
- Sleep, Silence, Bleeding, Freeze, Curse, Stone and Stun attacks

## Rewards

Rewards are sent **by mail** when the boss dies. They come from your **battle score**, so damage dealers **and**
supporters are rewarded:

| Battle stat | Points |
|---|---|
| Damage dealt to the boss | 1 per {{ "{:,}".format(per) }} damage |
| Buffs given to **other** players (party members or anyone on the map, songs and dances included) | 1 per {{ scalar(wb, "bs_buff_per_pt", "World Boss") }} buffs (max {{ scalar(wb, "bs_buff_cap", "World Boss") }}) |
| Skills used on the boss | 1 per {{ scalar(wb, "bs_skill_per_pt", "World Boss") }} skills (max {{ scalar(wb, "bs_skill_cap", "World Boss") }}) |
| HP healed on **other** players | 1 per {{ "{:,}".format(scalar(wb, "bs_heal_per_pt", "World Boss")) }} HP (max {{ scalar(wb, "bs_heal_cap", "World Boss") }}) |
| Other players revived after the boss killed them | {{ scalar(wb, "bs_revive_pt", "World Boss") }} each (max {{ scalar(wb, "bs_revive_cap", "World Boss") }}) |

- Every point gives **{{ scalar(wb, "soul_amount", "World Boss") }} {{ item(scalar(wb, "soul_item", "World Boss")) }}**,
  up to **{{ "{:,}".format(scalar(wb, "soul_cap", "World Boss")) }} souls in total**. This limit includes the party
  bonus and guardian bounty below; only the {{ item_name(30034) }} bonus is added on top.
- There is **no base reward**: a single hit gives nothing. Guardian hunters with no point only get their guardian bounty.
- **Fair-play rules:** self-buffs and self-heals do not count. A buff only counts if it really lands, and the
  same buff on the same player counts once per minute. Only HP really restored counts (healing someone at full HP
  gives nothing), and healing the boss never counts. A revive only counts if the World Boss itself killed that player (dying to your own skills gives nothing), and reviving the same player counts once per minute. Skills on the
  boss count at most once per second.
- **Party bonus:** +{{ scalar(wb, "party_bonus_per", "World Boss") }}% of your own score souls for every other party
  member who also earned score souls (up to +{{ scalar(wb, "party_bonus_max", "World Boss") }}%, a full party).
- **Guardian bounty:** +{{ scalar(wb, "guard_bounty", "World Boss") }} souls for every guardian you kill (max
  {{ scalar(wb, "guard_bounty_cap", "World Boss") }} per fight).
- You must still be **on the boss map** when it dies, and not idle for more than
  **{{ scalar(wb, "idle_limit", "World Boss") }} seconds** (time spent waiting before the gate opens does not count).
- Only **one reward per computer**: if several of your characters took part, only the one with the best score
  is rewarded.
- Your battle stats are shown in your chat window and in the reward mail, and the top scores are posted on Discord.

Every rewarded player also has a chance at these extra items:

| Reward | Amount | Chance |
|---|---|---|
{% for i in w.reward_item %}| {{ item(i) }} | {{ w.reward_min[loop.index0] }} ~ {{ w.reward_max[loop.index0] }} | {{ w.reward_rate[loop.index0] }}% |
{% endfor %}

Having {{ item(30034) }} active adds **{{ scalar(wb, "rental_bonus_extra", "World Boss") }}** extra {{ item_name(30007) }} to your reward.

Spend MVP Souls at the [World Boss Merchant](../shops/world-boss-merchant.md).

## Possible maps

{% set maps = arrays("npc/miracle/wb_new(non-regen).txt", "World Boss")["wb_maps$"] %}
{% for m in maps %}`{{ m }}`{% if not loop.last %}, {% endif %}{% endfor %}
