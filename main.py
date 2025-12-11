import argparse
import sys
from repository import Repository


def main():
    """
    First we have to take some input from the terminal
    so we are using argparse for that!!!

    -> argparse: This is Python's standard tool for handling command-line arguments.

    -> parser: This is the main object that understands the overall program usage.

    -> sub_parser: This is what allows you to define sub-commands like init and add.

    -> dest="command": This is crucial. It tells argparse to save the name of the command used (e.g., "init" or "add") into a variable named arg.command.

    -> arg = parser.parse_args(): This executes the parsing. If you type python main.py init, the arg object now has a property arg.command which equals "init".

    """

    # initial parser
    parser = argparse.ArgumentParser(description="Git Clone Using Python")

    # sub parser :- used in the sub commands we write in the terminal (git init :- so init can bbe accessed through this subparser)
    sub_parser = parser.add_subparsers(dest="command", help="Available Commands")

    # init command
    init_parser = sub_parser.add_parser("init", help="Initializes a Repository")

    # add command
    add_parser = sub_parser.add_parser(
        "add", help="Add files and Directories to the staging area"
    )
    add_parser.add_argument(
        "paths",
        nargs="+",  # nargs stands for "number of arguments." nargs stands for "number of arguments."
        help="Files and Directories to add",
    )

    # commit command
    commit_parser = sub_parser.add_parser("commit", help="Create a new commit")
    commit_parser.add_argument("-m", "--message", help="Commit Message", required=True)
    commit_parser.add_argument("--author", help="Author name and email")

    # checkout  command
    checkout_parser = sub_parser.add_parser(
        "checkout", help="Create/Manage a new branch"
    )
    checkout_parser.add_argument("branch", help="Branch to switch to")
    checkout_parser.add_argument(
        "-b",
        "--create-branch",
        help="Creates a new Branch and checkout to it",
        action="store_true",
    )

    # branch command
    branch_parser = sub_parser.add_parser("branch", help="List or Mananges Branches.")

    branch_parser.add_argument("name", nargs="?")

    branch_parser.add_argument(
        "-b",
        "--branch",
        action="store_true",
        help="Create a new branch",
    )

    branch_parser.add_argument(
        "-d",
        "--delete",
        action="store_true",
        help="Deletes a branch",
    )

    # log command

    log_parser = sub_parser.add_parser("log", help=" Show commit History")

    log_parser.add_argument(
        "-n", "--max-count", type=int, default=10, help="Limit commits shown"
    )

    # status command

    status_parser = sub_parser.add_parser("status", help="Show repository status")

    # stores the aegument that user enters in the terminal
    arg = parser.parse_args()

    """
    if user put something like :- git or pyhton main.py (in our case) 
    we will show some help message.
    """
    if not arg.command:
        parser.print_help()  # prints the help message
        return

    # print(arg)
    repo = Repository()
    try:
        if arg.command == "init":
            if not repo.init():
                print(f"Repository Already Exists")
                return
        elif arg.command == "add":
            if not repo.git_dir.exists():
                print("Not a git directory")
                return
            for path in arg.paths:  # arg.paths is set to a list: ['README.md', 'src/'].
                repo.add_path(path)
        elif arg.command == "commit":
            if not repo.git_dir.exists():
                print("Not a git directory")
                return
            author = arg.author or "PyGit user <user@pygit.com>"
            repo.commit(arg.message, author)
        elif arg.command == "checkout":
            if not repo.git_dir.exists():
                print("Not a git directory")
                return
            repo.checkout(arg.branch, arg.create_branch)
        elif arg.command == "branch":
            if not repo.git_dir.exists():
                print("Not a git directory")
                return
            repo.branch(arg.name, arg.delete)
        elif arg.command == "log":
            if not repo.git_dir.exists():
                print("Not a git directory")
                return
            repo.log(arg.max_count)
        elif arg.command == "status":
            if not repo.git_dir.exists():
                print("Not a git directory")
                return
            repo.status()

    except Exception as e:
        print(f"Error:- {e}")
        sys.exit(1)


main()
