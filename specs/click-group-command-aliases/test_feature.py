import click
from click.testing import CliRunner


def test_alias_invokes_registered_command_and_uses_canonical_name():
    observed_names = []

    @click.group(command_aliases={"co": "checkout"})
    def cli():
        pass

    @cli.command()
    @click.pass_context
    def checkout(ctx):
        observed_names.append(ctx.info_name)
        click.echo("checked out")

    result = CliRunner().invoke(cli, ["co"])

    assert result.exit_code == 0, result.output
    assert result.output == "checked out\n"
    assert observed_names == ["checkout"]


def test_alias_does_not_appear_in_help_or_completion():
    @click.group(command_aliases={"co": "checkout"})
    def cli():
        pass

    @cli.command()
    def checkout():
        """Switch to a branch."""

    runner = CliRunner()
    help_result = runner.invoke(cli, ["--help"])

    assert help_result.exit_code == 0
    assert "checkout" in help_result.output
    assert "co " not in help_result.output

    context = cli.make_context("cli", [], resilient_parsing=True)
    completion_names = [item.value for item in cli.shell_complete(context, "")]
    assert "checkout" in completion_names
    assert "co" not in completion_names


def test_alias_help_uses_canonical_command_path():
    @click.group(command_aliases={"co": "checkout"})
    def cli():
        pass

    @cli.command()
    def checkout():
        pass

    result = CliRunner().invoke(cli, ["co", "--help"])

    assert result.exit_code == 0
    assert result.output.startswith("Usage: cli checkout")


def test_nested_group_aliases_are_scoped_to_their_group():
    @click.group(command_aliases={"co": "checkout"})
    def cli():
        pass

    @cli.group(command_aliases={"ls": "list"})
    def checkout():
        pass

    @checkout.command()
    def list():
        click.echo("listed")

    result = CliRunner().invoke(cli, ["co", "ls"])

    assert result.exit_code == 0, result.output
    assert result.output == "listed\n"


def test_registered_command_takes_precedence_over_alias_name():
    @click.group(command_aliases={"ship": "checkout"})
    def cli():
        pass

    @cli.command()
    def ship():
        click.echo("ship")

    @cli.command()
    def checkout():
        click.echo("checkout")

    result = CliRunner().invoke(cli, ["ship"])

    assert result.exit_code == 0
    assert result.output == "ship\n"


def test_alias_to_missing_command_uses_normal_unknown_command_error():
    @click.group(command_aliases={"co": "missing"})
    def cli():
        pass

    result = CliRunner().invoke(cli, ["co"])

    assert result.exit_code == 2
    assert "No such command 'co'." in result.output


def test_existing_positional_group_arguments_keep_their_meaning():
    group = click.Group("cli", {}, True)

    assert group.invoke_without_command is True
    assert group.no_args_is_help is False
