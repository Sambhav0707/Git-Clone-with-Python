# PyGit - Python Implementation of Git

## Overview

A custom implementation of Git written in Python, designed to help understand the internal workings of version control systems. It mimics core Git functionalities by interacting directly with the filesystem and implementing Git's object storage model (Blobs, Trees, Commits).

## Features

- **Init**: Initialize a new empty repository with the `.pygit` structure.
- **Add**: Stage files and directories recursively to the index.
- **Commit**: Snapshot the staged changes and save them to the object database.
- **Status**: View different states of files:
  - Changes to be committed (staged)
  - Changes not staged for commit (modified)
  - Untracked files
  - Deleted files
- **Log**: View the commit history for the current branch.
- **Branch Management**:
  - List branches (`branch`)
  - Create new branches (`branch <name>` or `checkout -b`)
  - Delete branches (`branch -d`)
- **Checkout**: Switch between branches and restore the working directory state.

## Usage

Run the tool using `models.py`'s entry point `main.py`:

```bash
# Initialize a new repository
python main.py init

# Add files to staging
python main.py add <file_or_directory>
# Example: python main.py add models.py

# Commit changes
python main.py commit -m "Your commit message"
# Optional author: python main.py commit -m "msg" --author "Name <email>"

# Check repository status
python main.py status

# View commit history
python main.py log
# Limit output: python main.py log -n 5

# Create and switch to a new branch
python main.py checkout -b feature-branch

# Switch back into master
python main.py checkout master

# List branches
python main.py branch

# Delete a branch
python main.py branch -d feature-branch
```

## Technical Architecture

The project is structured into three main modules:

### 1. `models.py` - Git Objects

Defines the core data structures used by Git.

- **GitObject**: Base class for all objects. Handles SHA-1 hashing and zlib compression/decompression.
- **Blob**: Stores raw file content.
- **Tree**: Represents directories. Stores a list of entries (files/subtrees) with their modes, names, and hashes.
- **Commit**: Represents a specific version of the project. Contains the tree hash, parent commit hash(es), author/committer info, and the message.

### 2. `repository.py` - Core Logic

Manages the `.pygit` directory and performs file operations.

- **Repository Class**:
  - `init()`: Sets up `.pygit/` with `objects`, `refs`, and `HEAD`.
  - `add_path()`: Handles adding both files and directories.
  - `commit()`: Creates a commit object from the current index (staging area).
  - `checkout()`: Switches HEAD and updates files in the working directory to match the target commit's tree.
  - `status()`: Compares the working directory, index, and HEAD tree to determine file states.

### 3. `main.py` - CLI Interface

Uses `argparse` to parse command-line arguments and invoke the appropriate methods from the `Repository` class.

## Data Storage

- **Objects**: Stored in `.pygit/objects`, hashed by SHA-1. The first 2 characters of the hash form the directory name, and the remaining 38 form the filename.
- **Refs**: Branch pointers stored in `.pygit/refs/heads`.
- **HEAD**: A file pointing to the current branch ref (e.g., `ref: refs/heads/master`).
- **Index**: A JSON file (`.pygit/index`) mapping file paths to their blob hashes, representing the staging area.
