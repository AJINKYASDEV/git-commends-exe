#!/usr/bin/env python3
"""
Git GUI Runner
==============

A small, dependency-free (stdlib only) Tkinter front-end for the handful
of git commands people run over and over from a terminal:

    git init
    git add .
    git commit -m "<message>"
    git push <remote> <branch>
    git pull <remote> <branch>
    git clone <url>
    git remote add <name> <url>
    git branch -M <name>

Every button builds the exact command line, runs it with `subprocess`
inside the repo path you specify, and streams stdout/stderr into the
output pane so you always see exactly what was executed and what git
said back.

Run with:
    python git_gui.py

Requires: Python 3.8+ (tkinter ships with the standard CPython installer
on Windows/macOS; on Linux install `python3-tk` if it's missing).
"""

from __future__ import annotations

import os
import shlex
import subprocess
import sys
import threading
import tkinter as tk
from tkinter import filedialog, messagebox, ttk
from typing import List, Optional


class GitGUI(tk.Tk):
    """Main application window."""

    def __init__(self) -> None:
        super().__init__()
        self.title("Git GUI Runner")
        self.geometry("880x720")
        self.minsize(760, 640)

        # Serialize command execution so the output log stays readable
        # and two git processes never fight over the same .git/index.
        self._run_lock = threading.Lock()

        self._build_style()
        self._build_layout()

    # ------------------------------------------------------------------ #
    # UI construction
    # ------------------------------------------------------------------ #
    def _build_style(self) -> None:
        style = ttk.Style(self)
        try:
            style.theme_use("clam")
        except tk.TclError:
            pass
        style.configure("Section.TLabelframe.Label", font=("Segoe UI", 10, "bold"))
        style.configure("TButton", padding=6)
        style.configure("Run.TButton", padding=6, font=("Segoe UI", 9, "bold"))

    def _build_layout(self) -> None:
        root = ttk.Frame(self, padding=10)
        root.pack(fill="both", expand=True)
        root.columnconfigure(0, weight=1)

        self._build_path_section(root, row=0)
        self._build_basic_section(root, row=1)
        self._build_commit_section(row=2, parent=root)
        self._build_push_pull_section(root, row=3)
        self._build_clone_section(root, row=4)
        self._build_remote_section(root, row=5)
        self._build_branch_section(root, row=6)
        self._build_output_section(root, row=7)

    # -- Repository path ------------------------------------------------ #
    def _build_path_section(self, parent: ttk.Frame, row: int) -> None:
        frame = ttk.LabelFrame(parent, text="Repository Path", style="Section.TLabelframe")
        frame.grid(row=row, column=0, sticky="ew", pady=(0, 8))
        frame.columnconfigure(0, weight=1)

        self.path_var = tk.StringVar(value=os.getcwd())
        entry = ttk.Entry(frame, textvariable=self.path_var)
        entry.grid(row=0, column=0, sticky="ew", padx=(8, 4), pady=8)

        ttk.Button(frame, text="Browse...", command=self._browse_path).grid(
            row=0, column=1, padx=(0, 8), pady=8
        )

    def _browse_path(self) -> None:
        chosen = filedialog.askdirectory(initialdir=self.path_var.get() or os.getcwd())
        if chosen:
            self.path_var.set(chosen)

    # -- git init / git add . ------------------------------------------- #
    def _build_basic_section(self, parent: ttk.Frame, row: int) -> None:
        frame = ttk.LabelFrame(parent, text="Init / Stage", style="Section.TLabelframe")
        frame.grid(row=row, column=0, sticky="ew", pady=(0, 8))

        ttk.Button(
            frame, text="git init", style="Run.TButton", command=self._run_init
        ).grid(row=0, column=0, padx=8, pady=8)

        ttk.Button(
            frame, text="git add .", style="Run.TButton", command=self._run_add
        ).grid(row=0, column=1, padx=8, pady=8)

    # -- git commit ------------------------------------------------------ #
    def _build_commit_section(self, parent: ttk.Frame, row: int) -> None:
        frame = ttk.LabelFrame(parent, text="Commit", style="Section.TLabelframe")
        frame.grid(row=row, column=0, sticky="ew", pady=(0, 8))
        frame.columnconfigure(0, weight=1)

        self.commit_msg_var = tk.StringVar()
        entry = ttk.Entry(frame, textvariable=self.commit_msg_var)
        entry.grid(row=0, column=0, sticky="ew", padx=(8, 4), pady=8)
        entry.bind("<Return>", lambda _e: self._run_commit())

        ttk.Button(
            frame, text='git commit -m "..."', style="Run.TButton",
            command=self._run_commit,
        ).grid(row=0, column=1, padx=(0, 8), pady=8)

    # -- git push / pull -------------------------------------------------- #
    def _build_push_pull_section(self, parent: ttk.Frame, row: int) -> None:
        frame = ttk.LabelFrame(parent, text="Push / Pull", style="Section.TLabelframe")
        frame.grid(row=row, column=0, sticky="ew", pady=(0, 8))
        for col in (1, 3):
            frame.columnconfigure(col, weight=1)

        # Push
        self.push_remote_var = tk.StringVar(value="origin")
        self.push_branch_var = tk.StringVar(value="main")

        ttk.Label(frame, text="Remote:").grid(row=0, column=0, padx=(8, 4), pady=8, sticky="e")
        ttk.Entry(frame, textvariable=self.push_remote_var, width=14).grid(
            row=0, column=1, padx=(0, 8), pady=8, sticky="ew"
        )
        ttk.Label(frame, text="Branch:").grid(row=0, column=2, padx=(8, 4), pady=8, sticky="e")
        ttk.Entry(frame, textvariable=self.push_branch_var, width=14).grid(
            row=0, column=3, padx=(0, 8), pady=8, sticky="ew"
        )
        ttk.Button(
            frame, text="git push", style="Run.TButton", command=self._run_push
        ).grid(row=0, column=4, padx=8, pady=8)

        # Pull
        self.pull_remote_var = tk.StringVar(value="origin")
        self.pull_branch_var = tk.StringVar(value="main")

        ttk.Label(frame, text="Remote:").grid(row=1, column=0, padx=(8, 4), pady=8, sticky="e")
        ttk.Entry(frame, textvariable=self.pull_remote_var, width=14).grid(
            row=1, column=1, padx=(0, 8), pady=8, sticky="ew"
        )
        ttk.Label(frame, text="Branch:").grid(row=1, column=2, padx=(8, 4), pady=8, sticky="e")
        ttk.Entry(frame, textvariable=self.pull_branch_var, width=14).grid(
            row=1, column=3, padx=(0, 8), pady=8, sticky="ew"
        )
        ttk.Button(
            frame, text="git pull", style="Run.TButton", command=self._run_pull
        ).grid(row=1, column=4, padx=8, pady=8)

    # -- git clone --------------------------------------------------------- #
    def _build_clone_section(self, parent: ttk.Frame, row: int) -> None:
        frame = ttk.LabelFrame(parent, text="Clone", style="Section.TLabelframe")
        frame.grid(row=row, column=0, sticky="ew", pady=(0, 8))
        frame.columnconfigure(0, weight=1)

        self.clone_url_var = tk.StringVar()
        entry = ttk.Entry(frame, textvariable=self.clone_url_var)
        entry.grid(row=0, column=0, sticky="ew", padx=(8, 4), pady=8)
        entry.bind("<Return>", lambda _e: self._run_clone())

        ttk.Button(
            frame, text="git clone", style="Run.TButton", command=self._run_clone
        ).grid(row=0, column=1, padx=(0, 8), pady=8)

    # -- git remote add ------------------------------------------------------ #
    def _build_remote_section(self, parent: ttk.Frame, row: int) -> None:
        frame = ttk.LabelFrame(parent, text="Remote", style="Section.TLabelframe")
        frame.grid(row=row, column=0, sticky="ew", pady=(0, 8))
        frame.columnconfigure(1, weight=2)
        frame.columnconfigure(3, weight=3)

        self.remote_name_var = tk.StringVar(value="origin")
        self.remote_url_var = tk.StringVar()

        ttk.Label(frame, text="Name:").grid(row=0, column=0, padx=(8, 4), pady=8, sticky="e")
        ttk.Entry(frame, textvariable=self.remote_name_var, width=14).grid(
            row=0, column=1, padx=(0, 8), pady=8, sticky="ew"
        )
        ttk.Label(frame, text="URL:").grid(row=0, column=2, padx=(8, 4), pady=8, sticky="e")
        ttk.Entry(frame, textvariable=self.remote_url_var).grid(
            row=0, column=3, padx=(0, 8), pady=8, sticky="ew"
        )
        ttk.Button(
            frame, text="git remote add", style="Run.TButton",
            command=self._run_remote_add,
        ).grid(row=0, column=4, padx=8, pady=8)

    # -- git branch -M -------------------------------------------------------- #
    def _build_branch_section(self, parent: ttk.Frame, row: int) -> None:
        frame = ttk.LabelFrame(parent, text="Rename Branch", style="Section.TLabelframe")
        frame.grid(row=row, column=0, sticky="ew", pady=(0, 8))
        frame.columnconfigure(0, weight=1)

        self.branch_rename_var = tk.StringVar(value="main")
        entry = ttk.Entry(frame, textvariable=self.branch_rename_var)
        entry.grid(row=0, column=0, sticky="ew", padx=(8, 4), pady=8)
        entry.bind("<Return>", lambda _e: self._run_branch_rename())

        ttk.Button(
            frame, text="git branch -M", style="Run.TButton",
            command=self._run_branch_rename,
        ).grid(row=0, column=1, padx=(0, 8), pady=8)

    # -- Output console -------------------------------------------------------- #
    def _build_output_section(self, parent: ttk.Frame, row: int) -> None:
        frame = ttk.LabelFrame(parent, text="Output", style="Section.TLabelframe")
        frame.grid(row=row, column=0, sticky="nsew", pady=(0, 0))
        parent.rowconfigure(row, weight=1)
        frame.columnconfigure(0, weight=1)
        frame.rowconfigure(0, weight=1)

        text_frame = ttk.Frame(frame)
        text_frame.grid(row=0, column=0, sticky="nsew", padx=8, pady=(8, 4))
        frame.rowconfigure(0, weight=1)
        text_frame.columnconfigure(0, weight=1)
        text_frame.rowconfigure(0, weight=1)

        self.output_text = tk.Text(
            text_frame, wrap="word", height=16, bg="#111111", fg="#e6e6e6",
            insertbackground="#e6e6e6", font=("Consolas", 10),
        )
        self.output_text.grid(row=0, column=0, sticky="nsew")
        self.output_text.tag_configure("cmd", foreground="#7ec8ff")
        self.output_text.tag_configure("err", foreground="#ff6b6b")
        self.output_text.tag_configure("ok", foreground="#8ce99a")
        self.output_text.configure(state="disabled")

        scrollbar = ttk.Scrollbar(text_frame, command=self.output_text.yview)
        scrollbar.grid(row=0, column=1, sticky="ns")
        self.output_text.configure(yscrollcommand=scrollbar.set)

        btn_row = ttk.Frame(frame)
        btn_row.grid(row=1, column=0, sticky="e", padx=8, pady=(0, 8))
        ttk.Button(btn_row, text="Clear Output", command=self._clear_output).pack()

    # ------------------------------------------------------------------ #
    # Output helpers
    # ------------------------------------------------------------------ #
    def _clear_output(self) -> None:
        self.output_text.configure(state="normal")
        self.output_text.delete("1.0", "end")
        self.output_text.configure(state="disabled")

    def _append_output(self, text: str, tag: Optional[str] = None) -> None:
        self.output_text.configure(state="normal")
        if tag:
            self.output_text.insert("end", text, tag)
        else:
            self.output_text.insert("end", text)
        self.output_text.see("end")
        self.output_text.configure(state="disabled")

    # ------------------------------------------------------------------ #
    # Command execution
    # ------------------------------------------------------------------ #
    def _current_path(self) -> str:
        return self.path_var.get().strip() or os.getcwd()

    def _run_command(self, args: List[str], cwd: Optional[str] = None) -> None:
        """Run a git command in a background thread and stream output."""
        display_cmd = " ".join(shlex.quote(a) for a in args)
        work_dir = cwd if cwd is not None else self._current_path()

        if not os.path.isdir(work_dir):
            messagebox.showerror("Invalid Path", f"Directory does not exist:\n{work_dir}")
            return

        self._append_output(f"\n$ {display_cmd}\n(in {work_dir})\n", tag="cmd")

        def worker() -> None:
            with self._run_lock:
                try:
                    proc = subprocess.Popen(
                        args,
                        cwd=work_dir,
                        stdout=subprocess.PIPE,
                        stderr=subprocess.STDOUT,
                        text=True,
                        bufsize=1,
                    )
                except FileNotFoundError:
                    self.after(
                        0,
                        self._append_output,
                        "ERROR: git executable not found. "
                        "Make sure git is installed and on your PATH.\n",
                        "err",
                    )
                    return
                except Exception as exc:  # noqa: BLE001
                    self.after(0, self._append_output, f"ERROR: {exc}\n", "err")
                    return

                assert proc.stdout is not None
                for line in proc.stdout:
                    self.after(0, self._append_output, line)
                proc.wait()

                if proc.returncode == 0:
                    self.after(
                        0, self._append_output,
                        f"[done, exit code {proc.returncode}]\n", "ok",
                    )
                else:
                    self.after(
                        0, self._append_output,
                        f"[failed, exit code {proc.returncode}]\n", "err",
                    )

        threading.Thread(target=worker, daemon=True).start()

    # ------------------------------------------------------------------ #
    # Button handlers — one per git operation
    # ------------------------------------------------------------------ #
    def _run_init(self) -> None:
        self._run_command(["git", "init"])

    def _run_add(self) -> None:
        self._run_command(["git", "add", "."])

    def _run_commit(self) -> None:
        message = self.commit_msg_var.get().strip()
        if not message:
            messagebox.showwarning("Commit message required", "Enter a commit message first.")
            return
        self._run_command(["git", "commit", "-m", message])

    def _run_push(self) -> None:
        remote = self.push_remote_var.get().strip() or "origin"
        branch = self.push_branch_var.get().strip()
        args = ["git", "push", remote]
        if branch:
            args.append(branch)
        self._run_command(args)

    def _run_pull(self) -> None:
        remote = self.pull_remote_var.get().strip() or "origin"
        branch = self.pull_branch_var.get().strip()
        args = ["git", "pull", remote]
        if branch:
            args.append(branch)
        self._run_command(args)

    def _run_clone(self) -> None:
        url = self.clone_url_var.get().strip()
        if not url:
            messagebox.showwarning("URL required", "Enter a repository URL to clone.")
            return
        # Clone runs *from* the chosen path (the parent directory the new
        # repo folder will be created inside), not inside a repo itself.
        self._run_command(["git", "clone", url], cwd=self._current_path())

    def _run_remote_add(self) -> None:
        name = self.remote_name_var.get().strip() or "origin"
        url = self.remote_url_var.get().strip()
        if not url:
            messagebox.showwarning("URL required", "Enter a remote URL.")
            return
        self._run_command(["git", "remote", "add", name, url])

    def _run_branch_rename(self) -> None:
        name = self.branch_rename_var.get().strip()
        if not name:
            messagebox.showwarning("Branch name required", "Enter a branch name.")
            return
        self._run_command(["git", "branch", "-M", name])


def main() -> None:
    try:
        app = GitGUI()
    except tk.TclError as exc:
        print(
            "Failed to start the GUI (tkinter/display issue): "
            f"{exc}\nOn Linux, install the 'python3-tk' package.",
            file=sys.stderr,
        )
        sys.exit(1)
    app.mainloop()


if __name__ == "__main__":
    main()
