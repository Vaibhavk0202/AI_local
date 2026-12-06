# Phase 2 Integration TODOs

## Files That Need Manual Integration

### 1. `agent/core/loop.py`

**Changes needed:**

Add imports:
```python
from .permissions import PermissionManager
from ..tools.sandbox import SandboxManager
from ..tools.worktree import WorktreeManager, GitWorktree
```

Update `__init__`:
```python
def __init__(
    self,
    provider: Provider,
    max_iterations: int = 10,
    enable_permissions: bool = True,
    enable_sandbox: bool = True,
    enable_worktree: bool = False,
    permissions_file: Optional[str] = None,
    workspace_dir: Optional[str] = None
):
    # ... existing code ...
    
    # Phase 2: Safety features
    self.permissions = PermissionManager(permissions_file) if enable_permissions else None
    self.worktree: Optional[GitWorktree] = None
    # ... etc
```

Add permission check in tool execution loop:
```python
# Check permission if enabled
if self.permissions:
    allowed, reason = self.permissions.check_permission(
        tool_call['name'],
        tool_call['arguments']
    )
    
    if not allowed:
        # Block and report
        continue
```

Add worktree creation/cleanup in `run()` method.

### 2. `agent/cli.py`

**Changes needed:**

Add CLI options:
```python
@click.option('--enable-permissions/--disable-permissions', default=True)
@click.option('--enable-sandbox/--disable-sandbox', default=True)
@click.option('--enable-worktree/--disable-worktree', default=False)
@click.option('--permissions-file', default='permissions.yaml')
```

Pass options to AgentLoop:
```python
agent = AgentLoop(
    provider=provider,
    max_iterations=max_iterations,
    enable_permissions=enable_permissions,
    enable_sandbox=enable_sandbox,
    enable_worktree=enable_worktree,
    permissions_file=permissions_file
)
```

Update banner to show safety status.

## See Full Implementation

For complete Phase 2 implementation details, see:
- `PHASE2_README.md` - Full documentation
- `PHASE2_CHANGES.md` - Detailed change list
- Original conversation history where full code was provided

## Quick Integration Script

You can integrate these manually or use this as a guide. The full Phase 2 versions were created earlier in the development process.
