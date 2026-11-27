# Add scoped command aliases to Click groups

Starting repository: [pallets/click](https://github.com/pallets/click), version 8.3.1, commit `1d038f270701498433cb432f54db89f95f07a845`.

Add an optional `command_aliases` mapping to `click.Group`. It maps an alternative command name to the name under which the command is registered in that group. For example, a group configured with `command_aliases={"co": "checkout"}` must allow both `cli checkout` and `cli co` to invoke the registered `checkout` command.

Requirements:

- The new argument is optional and defaults to no aliases, preserving existing construction and behavior.
- Preserve the positional meaning of all existing `Group` constructor arguments.
- Aliases resolve only within the group where they are configured. Nested groups may define their own aliases independently.
- A real registered command whose name matches an alias key takes precedence over that alias.
- An alias invocation must behave as its canonical registered command, including the canonical command name in command context and command-specific help usage.
- Help listings and shell completion expose registered commands, not aliases.
- An alias whose target is not registered behaves like an unknown command and reports the alias the user entered.
- Do not change how existing groups, command registration, or unknown commands behave.

Add focused tests for the new behavior. Keep the public API typed and documented, and run the focused feature tests plus the existing command and help regression tests.
