# Preweek Technical Documentation

## Technical Goal
The technical goal of the preweek is to setup the required infrastructure (tbaMUD, convert-world, preview) and asses how the different agent architectures are fit for our purpose.

1. Agent file with referenced files (e. g. AGENT.md).
2. Agent skills driven by main agent.
3. Filesystem Subagent driven by a coding harness

Other alternatives were in the presentation, but have never been discussed.

## Technical Uncertainty
- Is the agent loop effective in playing the MUD?
- How is the skill able to achive a better result compared the the agent loop alone?
- Do we need to create an interface to help the agent run the MUD?

## Technical Hypothesis
Probably we need a specialized agentic loop to cope with the telnet interface.

## Technical Observerations
Agent.md could not connect to the MUD, althou different approaches were used (bash, expect, python). Also the skill aproach did not work: it created unusable code.

## Technical Conclusions
The main goal should be broken down into more digestable tasks: login, control the MUD, develop a strategy to complete the game goal.

## Key Takeaway
The AI models were overwhelmed with the goal, regardless of using agent.md or skills aproach.
