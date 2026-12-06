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
def main(
    task: Optional[str],
    model: str,
    max_iterations: int,
    workspace: str
):
    """
    AI Agent - Autonomous task execution with LLMs.
    
    Usage:
        agent "read the README.md file"
        agent "fix the failing test in test_parser.py"
        agent "create a new Python module for data validation"
    """
    # Load environment variables
    load_dotenv()
    
    # Change to workspace directory
    os.chdir(workspace)
    
    # Banner
    console.print("\n[bold cyan]🤖 AI Agent - Phase 1 MVP[/bold cyan]")
    console.print(f"[dim]Model: {model} | Max iterations: {max_iterations}[/dim]\n")
    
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
        agent = AgentLoop(provider=provider, max_iterations=max_iterations)
        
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
