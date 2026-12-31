# i3 Documentation Review

The supplied URL (https://i3wm.org/docs/3.e/index.html) documents the obsolete 3.e generation. Its own index recommends upgrading to v4. The modern documentation index https://i3wm.org/docs/ identifies i3 v4.25.1.

Reviewed for the implementation:
- https://i3wm.org/docs/userguide.html — X11 window handling, bindings, modes, color classes, app assignment, startup, scratchpad, workspace/output movement, bar styling, modern gaps.
- https://i3wm.org/docs/i3bar-protocol.html — JSON status stream and individual text/color fields.
- https://i3wm.org/i3status/manpage.html — fallback status line module configuration.
- https://i3wm.org/docs/ipc.html — use the existing i3-msg executable for control and inspection rather than reimplementing socket IPC.
- https://i3wm.org/docs/layout-saving.html — optional persistent layout workflow; not imposed because stable window matching varies between platforms.
- https://i3wm.org/docs/multi-monitor.html — historical note about older graphics drivers; modern multi-output behavior is covered by the user guide.
- https://i3wm.org/docs/debugging.html — verify installed version and validate/reload before troubleshooting.
- https://i3wm.org/i3bar/manpage.html — i3 launches its configured bar; no standalone i3bar instance needed.

The project index also contains source-development/test-suite articles and older user-contributed configuration ideas. Those are not requirements for a user-level desktop theme; NIGHTWIRE relies on native i3 mechanisms, not patches to i3 itself.
