# Project scenarios

Start with a user or operator goal. Follow its analysis and design to the
files and checks that realize it. To work backwards, search this directory
for a file path or symbol, then read the use case on the matching page.

## Application goals

- [UC-01 · Run DevLog against the MariaDB cluster](UC-01.md).
  Operators can build the image and prepare access for both approved networks.
  Database migration is verified. The deployment runbook covers DNS,
  NodePorts and the installed client's endpoint.

## Shared capabilities

[Component scenarios](components/) describe the selected capabilities.
A starter records an expected behaviour for review. It proves neither
implementation nor deployment. Link these pages from application scenarios
and add a return link to each contributing component page.

Use repository-relative Markdown links. Check both directions when files
move. Keep the decision source, observation and acceptance result distinct.
