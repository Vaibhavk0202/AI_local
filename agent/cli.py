"""
Command-line interface for the agent.
"""

import sys
import os
from pathlib import Path
from typing import Optional

try:
    import click
    from rich.console import Console
    from dotenv import load_dotenv
except ImportError:
    print("Error: Required packages not installed.")
    print("Run: pip install -r requirements.txt")
    sys.exit(1)

from .models.gemini import GeminiProvider
from .core.loop import AgentLoop


console = Console()


@click.command()
@click.argument('task', required=False)
@click.option('--model', default='gemini', help='Model provider (gemini, claude)')
@click.option('--max-iterations', default=10, help='Maximum agent iterations')
@click.option('--workspace', default='.', help='Workspace directory')
@click.option('--enable-permissions/--disable-permissions', default=True, help='Enable permission system (Phase 2)')
@click.option('--enable-sandbox/--disable-sandbox', default=True, help='Enable command sandboxing (Phase 2)')
@click.option('--enable-worktree/--disable-worktree', default=False, help='Enable git worktree isolation (Phase 2)')
def main(
    task: Optional[str],
    model: str,
    max_iterations: int,
    workspace: str,
    enable_permissions: bool,
    enable_sandbox: bool,
    enable_worktree: bool
):
    """
    AI Agent - Autonomous task execution with LLMs.
    
    Usage:
        agent "read the README.md file"
        agent "fix the failing test in test_parser.py"
        agent "create a new Python module for data validation"
        
    Phase 2 Features:
        --enable-permissions    Gate operations (default: enabled)
        --enable-sandbox        Sandbox commands (default: enabled)
        --enable-worktree       Git worktree isolation (default: disabled)
    """
    # Load environment variables
    load_dotenv()
    
    # Change to workspace directory
    os.chdir(workspace)
    
    # Banner
    console.print("\n[bold cyan]🤖 AI Agent - Phase 2 (Safety & Isolation)[/bold cyan]")
    console.print(f"[dim]Model: {model} | Max iterations: {max_iterations}[/dim]")
    
    # Show safety features status
    safety_status = []
    if enable_permissions:
        safety_status.append("[green]✓ Permissions[/green]")
    else:
        safety_status.append("[red]✗ Permissions[/red]")
    
    if enable_sandbox:
        safety_status.append("[green]✓ Sandbox[/green]")
    else:
        safety_status.append("[red]✗ Sandbox[/red]")
    
    if enable_worktree:
        safety_status.append("[green]✓ Worktree[/green]")
    else:
        safety_status.append("[dim]○ Worktree[/dim]")
    
    console.print(f"[dim]Safety: {' | '.join(safety_status)}[/dim]\n")
    
    # Get task from argument or prompt
    if not task:
        task = console.input("[bold]Enter task:[/bold] ")
    
    if not task.strip():
        console.print("[red]Error: No task provided[/red]")
        sys.exit(1)
    
    console.print(f"\n[bold green]Task:[/bold green] {task}\n")
    
    try:
        # Initialize provider
        if model == 'gemini':
            provider = GeminiProvider()
        elif model == 'claude':
            # Will implement in Phase 6
            console.print("[red]Claude not yet implemented. Use --model gemini[/red]")
            sys.exit(1)
        else:
            console.print(f"[red]Unknown model: {model}[/red]")
            sys.exit(1)
        
        # Initialize agent loop
        agent = AgentLoop(
            provider=provider,
            max_iterations=max_iterations,
            enable_permissions=enable_permissions,
            enable_sandbox=enable_sandbox,
            enable_worktree=enable_worktree
        )
        
        # Run the task
        result = agent.run(task)
        
        console.print("\n[bold green]✅ Done![/bold green]")
        
    except ValueError as e:
        console.print(f"\n[red]Configuration Error:[/red] {e}")
        console.print("\n[yellow]Setup Instructions:[/yellow]")
        console.print("1. Copy .env.example to .env")
        console.print("2. Add your GEMINI_API_KEY (get from https://aistudio.google.com/app/apikey)")
        sys.exit(1)
    
    except KeyboardInterrupt:
        console.print("\n\n[yellow]Interrupted by user[/yellow]")
        sys.exit(0)
    
    except Exception as e:
        console.print(f"\n[red]Error:[/red] {e}")
        import traceback
        console.print(f"\n[dim]{traceback.format_exc()}[/dim]")
        sys.exit(1)


if __name__ == '__main__':
    main()
