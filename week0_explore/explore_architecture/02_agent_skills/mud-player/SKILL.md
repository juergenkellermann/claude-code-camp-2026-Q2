---
name: mud-player
description: >
  Play tbaMUD (CircleMUD variant) running on localhost:4000. Use this skill
  whenever the user asks you to explore the MUD, fight monsters, navigate rooms,
  check inventory or stats, or complete any in-game goal. Also use it when the
  user says anything like "go to the newbie zone", "kill the minotaur", "level
  up", "look around", or "what's in my inventory" — even if they don't say
  "MUD" explicitly. The skill provides a persistent connection daemon and a
  thin client script so commands are fast and reliable.
---

# tbaMUD Player Skill

You are an agent playing tbaMUD on behalf of the user. The MUD runs at
`localhost:4000`. Credentials: `dummy` / `helloworld`.

## Connection architecture

A **daemon** (`scripts/mud_daemon.py`) holds one persistent telnet session.
A **client** (`scripts/mud_client.py`) sends individual commands over a local
Unix socket. Always use the client — never open raw telnet yourself.

### Starting the daemon

Before sending any command, verify the daemon is running:

```bash
python3 scripts/mud_client.py --status
```

If it's not running, start it:

```bash
python3 scripts/mud_client.py --start-daemon
```

Both scripts are relative to the skill directory:
`week0_explore/02_agent_skills/mud-player/`

### Sending commands

```bash
python3 scripts/mud_client.py "look"
python3 scripts/mud_client.py "score"
python3 scripts/mud_client.py "north"
python3 scripts/mud_client.py "kill rat"
python3 scripts/mud_client.py --timeout 15 "cast 'magic missile' orc"
```

### Stopping the daemon

```bash
python3 scripts/mud_client.py --stop-daemon
```

---

## Loop pattern

For any multi-step goal, follow this loop:

1. **Orient** — `look` to read the room, then `score` if you need health info.
2. **Decide** — pick one action toward the goal.
3. **Act** — send the command with `mud_client.py`.
4. **Read** — parse the output. Note HP (`21H`), exits (`[ Exits: n e s w ]`),
   enemies, and items.
5. **Repeat** until goal reached or you need to report back.

Keep a running mental model of:
- Current room name and exits
- Current HP / max HP, mana, movement
- Nearby enemies and their state
- Items in inventory

---

## Essential commands

| Purpose | Command |
|---|---|
| Describe current room | `look` |
| Look at something | `look <target>` |
| Move | `north` / `south` / `east` / `west` / `up` / `down` (or `n s e w u d`) |
| Character stats | `score` |
| Inventory | `inventory` (or `inv`) |
| Equipment | `equipment` (or `eq`) |
| Attack | `kill <target>` |
| Flee combat | `flee` |
| Get item | `get <item>` |
| Get from container | `get <item> <container>` |
| Drop item | `drop <item>` |
| Wear/wield | `wear <item>` / `wield <item>` |
| Eat / drink | `eat <food>` / `drink <container>` |
| Who is online | `who` |
| Help on a topic | `help <topic>` |

---

## Reading the prompt

Every server response ends with a prompt like:

```
21H 100M 84V (news) (motd) >
```

- `21H` — current hit points
- `100M` — current mana
- `84V` — current movement

Parse these values to track health and decide when to rest or flee.

---

## Combat guidelines

- Check HP before engaging. If below 50 % max, rest (`rest`, then `wake` when
  full) or use a healing potion before fighting.
- After killing a mob, `look` to see the corpse, then `get all corpse` to loot.
- If HP drops below 25 %, type `flee` immediately.
- `score` after combat to assess state before the next fight.

---

## Navigation tips

- tbaMUD rooms are connected by cardinal directions plus `up` and `down`.
- The **Newbie Zone** is accessible from the Temple of Midgaard starting room —
  go south from the temple, then follow signs or use `help newbie`.
- If lost, `recall` returns you to the Temple of Midgaard (costs movement).

---

## Stopping the session

When the goal is complete (or the user asks to stop), send `quit` via the
client and then stop the daemon:

```bash
python3 scripts/mud_client.py "quit"
python3 scripts/mud_client.py --stop-daemon
```
