"""
Git worktree management for isolated task execution.

Each task gets its own git worktree, keeping main branch clean.
"""

import subprocess
import tempfile
import shutil
from pathlib import Path
from typing import Optional, List
import uuid


class WorktreeResult:
    """Result of a git operation."""
    
    def __init__(self, success: bool, output: str, error: Optional[str] = None):
        self.success = success
        self.output = output
        self.error = error
    
    def __str__(self) -> str:
        if self.success:
            return self.output
        else:
            return f"Error: {self.error}\n{self.output}"


class GitWorktree:
    """
    Manages a git worktree for isolated task execution.
    
    Workflow:
    1. Create worktree from current branch
    2. Agent works in worktree directory
    3. Generate diff when done
    4. User reviews and decides to merge or discard
    5. Clean up worktree
    """
    
    def __init__(
        self,
        repo_path: str,
        task_id: Optional[str] = None,
        base_branch: Optional[str] = None
    ):
        """
        Initialize worktree manager.
        
        Args:
            repo_path: Path to the git repository
            task_id: Unique task identifier
            base_branch: Base branch to branch from (default: current branch)
        """
        self.repo_path = Path(repo_path).resolve()
        self.task_id = task_id or str(uuid.uuid4())[:8]
        self.base_branch = base_branch
        
        # Worktree paths
        self.branch_name = f"agent-task-{self.task_id}"
        self.worktree_path: Optional[Path] = None
        
        # Check if we're in a git repo
        if not self._is_git_repo():
            raise ValueError(f"{repo_path} is not a git repository")
    
    def _is_git_repo(self) -> bool:
        """Check if the path is a git repository."""
        try:
            result = subprocess.run(
                ['git', 'rev-parse', '--git-dir'],
                cwd=self.repo_path,
                capture_output=True,
                timeout=5
            )
            return result.returncode == 0
        except:
            return False
    
    def _run_git(self, *args, cwd: Optional[Path] = None) -> WorktreeResult:
        """Run a git command."""
        try:
            result = subprocess.run(
                ['git'] + list(args),
                cwd=cwd or self.repo_path,
                capture_output=True,
                text=True,
                timeout=30
            )
            
            if result.returncode == 0:
                return WorktreeResult(True, result.stdout)
            else:
                return WorktreeResult(False, result.stdout, result.stderr)
        
        except subprocess.TimeoutExpired:
            return WorktreeResult(False, "", "Git command timed out")
        except Exception as e:
            return WorktreeResult(False, "", str(e))
    
    def create(self) -> WorktreeResult:
        """
        Create a new git worktree for this task.
        
        Returns:
            WorktreeResult with worktree path on success
        """
        # Determine base branch if not specified
        if not self.base_branch:
            result = self._run_git('branch', '--show-current')
            if not result.success:
                return WorktreeResult(False, "", "Could not determine current branch")
            self.base_branch = result.output.strip()
        
        # Create worktree in temp directory
        temp_dir = Path(tempfile.gettempdir())
        self.worktree_path = temp_dir / f"agent-worktree-{self.task_id}"
        
        # Remove if exists (from previous failed run)
        if self.worktree_path.exists():
            shutil.rmtree(self.worktree_path)
        
        # Create new worktree
        result = self._run_git(
            'worktree', 'add',
            '-b', self.branch_name,
            str(self.worktree_path),
            self.base_branch
        )
        
        if result.success:
            return WorktreeResult(
                True,
                f"Created worktree at {self.worktree_path} (branch: {self.branch_name})"
            )
        else:
            return result
    
    def get_path(self) -> Optional[Path]:
        """Get the worktree path."""
        return self.worktree_path
    
    def get_diff(self, base: Optional[str] = None) -> WorktreeResult:
        """
        Get diff between worktree and base branch.
        
        Args:
            base: Base branch to compare against (default: self.base_branch)
        
        Returns:
            WorktreeResult with diff output
        """
        if not self.worktree_path:
            return WorktreeResult(False, "", "Worktree not created")
        
        base_ref = base or self.base_branch
        
        result = self._run_git(
            'diff',
            base_ref,
            self.branch_name,
            cwd=self.worktree_path
        )
        
        return result
    
    def get_status(self) -> WorktreeResult:
        """Get git status in the worktree."""
        if not self.worktree_path:
            return WorktreeResult(False, "", "Worktree not created")
        
        return self._run_git('status', cwd=self.worktree_path)
    
    def commit_changes(self, message: str) -> WorktreeResult:
        """
        Commit all changes in the worktree.
        
        Args:
            message: Commit message
        
        Returns:
            WorktreeResult indicating success
        """
        if not self.worktree_path:
            return WorktreeResult(False, "", "Worktree not created")
        
        # Add all changes
        result = self._run_git('add', '.', cwd=self.worktree_path)
        if not result.success:
            return result
        
        # Commit
        result = self._run_git('commit', '-m', message, cwd=self.worktree_path)
        return result
    
    def merge_to_base(self) -> WorktreeResult:
        """
        Merge the worktree branch back to base branch.
        
        WARNING: This modifies the base branch!
        User should review diff before calling this.
        
        Returns:
            WorktreeResult indicating success
        """
        if not self.worktree_path:
            return WorktreeResult(False, "", "Worktree not created")
        
        # Switch to base branch
        result = self._run_git('checkout', self.base_branch)
        if not result.success:
            return result
        
        # Merge worktree branch
        result = self._run_git('merge', self.branch_name, '--no-ff')
        
        return result
    
    def cleanup(self, force: bool = False) -> WorktreeResult:
        """
        Remove the worktree and delete the branch.
        
        Args:
            force: Force removal even with uncommitted changes
        
        Returns:
            WorktreeResult indicating success
        """
        if not self.worktree_path:
            return WorktreeResult(True, "Worktree not created, nothing to clean")
        
        # Remove worktree
        force_flag = '--force' if force else None
        args = ['worktree', 'remove', str(self.worktree_path)]
        if force_flag:
            args.append(force_flag)
        
        result = self._run_git(*args)
        if not result.success:
            return result
        
        # Delete branch
        result = self._run_git('branch', '-D', self.branch_name)
        
        # Clean up directory if still exists
        if self.worktree_path.exists():
            try:
                shutil.rmtree(self.worktree_path)
            except:
                pass
        
        return result
    
    def list_changes(self) -> WorktreeResult:
        """
        List all changed files in the worktree.
        
        Returns:
            WorktreeResult with list of changed files
        """
        if not self.worktree_path:
            return WorktreeResult(False, "", "Worktree not created")
        
        # Get list of changed files
        result = self._run_git(
            'diff',
            '--name-status',
            self.base_branch,
            self.branch_name,
            cwd=self.worktree_path
        )
        
        return result


class WorktreeManager:
    """
    Manages multiple worktrees.
    
    Keeps track of active worktrees and provides cleanup.
    """
    
    def __init__(self, repo_path: str):
        self.repo_path = repo_path
        self.active_worktrees: List[GitWorktree] = []
    
    def create_worktree(
        self,
        task_id: Optional[str] = None,
        base_branch: Optional[str] = None
    ) -> GitWorktree:
        """
        Create a new worktree for a task.
        
        Args:
            task_id: Unique task identifier
            base_branch: Base branch to branch from
        
        Returns:
            GitWorktree instance
        """
        worktree = GitWorktree(self.repo_path, task_id, base_branch)
        result = worktree.create()
        
        if result.success:
            self.active_worktrees.append(worktree)
            return worktree
        else:
            raise RuntimeError(f"Failed to create worktree: {result.error}")
    
    def cleanup_all(self, force: bool = False) -> List[WorktreeResult]:
        """
        Clean up all active worktrees.
        
        Args:
            force: Force removal even with uncommitted changes
        
        Returns:
            List of WorktreeResult for each cleanup
        """
        results = []
        for worktree in self.active_worktrees:
            result = worktree.cleanup(force)
            results.append(result)
        
        self.active_worktrees.clear()
        return results
    
    def list_worktrees(self) -> WorktreeResult:
        """List all git worktrees in the repository."""
        try:
            result = subprocess.run(
                ['git', 'worktree', 'list'],
                cwd=self.repo_path,
                capture_output=True,
                text=True,
                timeout=10
            )
            
            if result.returncode == 0:
                return WorktreeResult(True, result.stdout)
            else:
                return WorktreeResult(False, result.stdout, result.stderr)
        
        except Exception as e:
            return WorktreeResult(False, "", str(e))
