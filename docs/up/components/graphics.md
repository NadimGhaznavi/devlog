# UC-GRAPHICS · Recognize projects across reports

[Project scenarios](../README.md) · [HTTP](http.md) · [Graphics 0.1.0](../../../.agents/skills/bmforge-graphics/SKILL.md)

A developer opens the hours report, selects a date and finds a project in the
daily table. Its position in the palette, color and pattern must stay the same
when the developer filters or switches views.

## Design

[Report](../../../devlog/activity/Report.py) assigns the
[ordered palette and patterns](../../../devlog/constants/DTracking.py)
before filtering. [Plotly](../../../devlog/server/static/report.js) and the
[daily table](../../../devlog/server/templates/history.html) share those
assignments. The original pattern ink is independent of the page background.

The [header](../../../devlog/server/templates/base.html) links home through
the [DevLog logo](../../../pages/images/devlog.png). The
[stylesheet](../../../devlog/server/static/style.css) places the original
[Graphics landscape](../../../.agents/skills/bmforge-graphics/assets/bear-and-moose/background.png)
behind the header and footer. [ReportHandler](../../../devlog/server/ReportHandler.py)
serves packaged copies so the running application needs neither the site nor the skills.

## Viperfish review against v2.1.2

- [Browser tests](../../../tests/test_browser.py) check all 20 assignments,
  legend entries, separators, filtered views, daily swatches, mobile labels
  and timing edits. With sample tasks, the rendered project markers, task
  boundaries, legend order and table swatches matched v2.1.2. The narrow
  chart rotates dates to make space for the daily totals.
- [HTTP checks](../../../tests/test_http.py) compare the two PNG responses
  with the originals. The [image build](../../../Containerfile) checks their
  inclusion. The [homepage](../../../index.md) shows three browser captures
  with sample data and the proposed release version.
- The BMForge 0.39.3 refresh and independent BMOps 0.4.1 skill affect
  development guidance. DevLog still uses its existing database and
  provisioning code. [Release checks](../../../tests/test_release_contract.py)
  verify the [adopted files](../../../tests/adopted-templates.sha256) against
  SHA-256 values from BMForge v0.37.0 (database and credentials) and v0.38.0
  (containerization), with the project slug substituted. The newer templates
  transfer provisioning to BMOps. The existing lifecycle and TLS tests still
  exercise DevLog's behavior. No test service or dependency was retired.
- Record the full candidate ID and final test results in the local release
  checkpoint. Publication, Pages delivery and [workload verification](../UC-01.md)
  are separate observations.
