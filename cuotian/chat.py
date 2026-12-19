"""Phase 1: text chat with Cuotian in the terminal."""

from __future__ import annotations

from rich.console import Console
from rich.markdown import Markdown
from rich.panel import Panel
from rich.table import Table

from cuotian import __version__
from cuotian.brain import Brain, NoProviderAvailable
from cuotian.config import PROJECT_ROOT, settings
from cuotian.memory import MemoryStore
from cuotian.tools import (
    PendingCodingTask,
    execute_action,
    is_cancel,
    is_confirm,
    parse_action,
    run_coding_agent,
)
from cuotian.updater import check_for_updates

console = Console()
CYAN = "#22d3ee"

HELP = """[bold]Commands[/bold]
  /help              ipakita ito
  /providers         tingnan ang mga provider at status
  /models <provider> tingnan ang available models ng provider (hal. /models groq)
  /use <provider>    gamitin lang ang isang provider (hal. /use groq)
  /auto              bumalik sa auto-switch
  /update            i-check kung may bagong version sa GitHub
  /reset             kalimutan ang usapan
  /exit              lumabas"""


def show_providers(brain: Brain) -> None:
    table = Table(title="AI Providers (pagkakasunod-sunod)", border_style=CYAN)
    table.add_column("#")
    table.add_column("Provider")
    table.add_column("Model")
    table.add_column("Status")
    for i, (name, model, state) in enumerate(brain.status(), 1):
        table.add_row(str(i), name, model, state)
    console.print(table)
    for err in brain.load_errors:
        console.print(f"[yellow]! {err}[/yellow]")


def main() -> None:
    name = settings.assistant_name
    console.print(
        Panel.fit(
            f"[bold {CYAN}]{name.upper()}[/] v{__version__}\n"
            f"[dim]Type /help para sa commands. Ctrl+C o /exit para lumabas.[/dim]",
            border_style=CYAN,
        )
    )

    if not (PROJECT_ROOT / ".env").exists():
        console.print(
            "[yellow]Walang .env file. Kopyahin ang [bold].env.example[/bold] bilang [bold].env[/bold] "
            "at ilagay ang API key mo.[/yellow]"
        )

    memory = MemoryStore()
    brain = Brain(settings, memory=memory)
    if not brain.providers:
        console.print("[red]Walang AI provider na may API key. Ayusin muna ang .env file.[/red]")
        for err in brain.load_errors:
            console.print(f"[yellow]! {err}[/yellow]")
        return

    console.print(f"[dim]Providers: {' -> '.join(brain.provider_names)}[/dim]\n")
    pending_coding: PendingCodingTask | None = None

    while True:
        try:
            text = console.input(f"[bold]{settings.user_title.capitalize()}[/bold] > ").strip()
        except (KeyboardInterrupt, EOFError):
            console.print(f"\n[{CYAN}]{name}: Paalam, {settings.user_title}! 👋[/]")
            break
        if not text:
            continue

        if pending_coding is not None:
            task = pending_coding
            pending_coding = None
            if is_confirm(text):
                with console.status(f"[orange1]Pinapagawa kay {task.agent}...[/]", spinner="dots"):
                    res = run_coding_agent(task.agent, task.project_path, task.task)
                color = "green" if res.ok else "red"
                console.print(f"[bold {color}]{res.agent.upper()} ({res.project})[/]")
                console.print(Markdown(res.output))
                console.print()
                continue
            if is_cancel(text):
                console.print(f"[{CYAN}]{name}: Okay {settings.user_title}, kinansel ko na.[/]\n")
                continue

        if text.startswith("/"):
            cmd, _, arg = text.partition(" ")
            cmd = cmd.lower()
            if cmd in ("/exit", "/quit"):
                console.print(f"[{CYAN}]{name}: Paalam, {settings.user_title}! 👋[/]")
                break
            elif cmd == "/help":
                console.print(HELP)
            elif cmd == "/providers":
                show_providers(brain)
            elif cmd == "/models":
                arg = arg.strip().lower() or (brain.provider_names[0] if brain.provider_names else "")
                match = next((p for p in brain.providers if p.name == arg), None)
                if not match:
                    console.print(f"[red]Hindi available: {arg}. Pagpipilian: {', '.join(brain.provider_names)}[/red]")
                else:
                    try:
                        with console.status(f"[{CYAN}]Kinukuha ang models ng {arg}...[/]", spinner="dots"):
                            models = match.list_models()
                        if models:
                            console.print(f"[bold {CYAN}]Models ng {arg} ({len(models)}):[/]")
                            for m in models:
                                console.print(f"  • {m}")
                        else:
                            console.print(f"[dim]Walang listahan ng models para sa {arg}.[/dim]")
                    except Exception as e:
                        console.print(f"[red]{e}[/red]")
            elif cmd == "/use":
                arg = arg.strip().lower()
                if arg in brain.all_provider_names:
                    brain.forced = arg
                    console.print(f"[green]Gagamitin lang ang {arg}.[/green]")
                else:
                    console.print(f"[red]Hindi available: {arg}. Pagpipilian: {', '.join(brain.all_provider_names)}[/red]")
            elif cmd == "/auto":
                brain.forced = None
                console.print("[green]Auto-switch ON.[/green]")
            elif cmd == "/update":
                with console.status(f"[{CYAN}]Checking GitHub for updates...[/]", spinner="dots"):
                    info = check_for_updates()
                if info.update_available and info.latest:
                    console.print(
                        f"[bold green]May bagong version: v{info.latest}[/] (current: v{info.current}). "
                        "I-run ang [bold].\\update[/bold] para mag-update."
                    )
                elif info.error:
                    console.print(f"[red]Hindi ma-check ang update: {info.error}[/red]")
                else:
                    console.print(f"[green]Up to date ka (v{info.current}).[/green]")
            elif cmd == "/reset":
                brain.reset()
                console.print("[green]Na-reset ang usapan.[/green]")
            else:
                console.print("[red]Hindi kilalang command. Type /help.[/red]")
            continue

        try:
            with console.status(f"[{CYAN}]{name} is thinking...[/]", spinner="dots"):
                reply = brain.ask(text)
        except NoProviderAvailable as e:
            console.print(f"[red]{e}[/red]")
            continue

        for err in reply.errors:
            console.print(f"[dim yellow]  ↪ {err}[/dim yellow]")
        clean_text, action = parse_action(reply.text)
        console.print(f"[bold {CYAN}]{name}[/] [dim]({reply.provider})[/dim]")
        if clean_text:
            console.print(Markdown(clean_text))
        if action is not None:
            outcome = execute_action(action, settings, memory=memory)
            if outcome.memory_changed:
                brain.refresh_system_prompt()
            if outcome.pending_coding is not None:
                pending_coding = outcome.pending_coding
            console.print(Markdown(f"⚙️ {outcome.message}"))
        console.print()


if __name__ == "__main__":
    main()
