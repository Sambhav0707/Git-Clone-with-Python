from __future__ import annotations
import json
from pathlib import Path
from time import ctime, time
from typing import Dict, List, Set, Optional
from models import GitObject, Blob, Tree, Commit

"""
A repo class
"""


class Repository:
    def __init__(self, path="."):
        """
        resolve() converts a path to an absolute path and resolves any symbolic links or relative components like . and ..
        Quick Comparison
        Code                          Input                Output
        Path(".")                     Current dir          .
        Path(".").resolve()           Current dir          /home/user/projects (absolute)
        Path("../parent")             Relative path        ../parent
        Path("../parent").resolve()   Relative path        /home/user/parent (absolute)
        """

        self.path = Path(
            path
        ).resolve()  # resolve() creates an absolute path (e.g., /home/user/myproject)
        self.git_dir = self.path / ".pygit"  # here / does the work of concatinating
        """
         self.git_dir = self.path / ".pygit": This uses the pathlib's / operator to reliably join the main directory with the hidden folder where all Git data lives.
         Result: All subsequent variables (self.object_dir, self.head_file, etc.) are now correctly defined as Path objects pointing to where the Git files should be.
        """

        # .git/objects (stores the files content)
        self.object_dir = self.git_dir / "objects"

        # .git/refs
        self.ref_dir = self.git_dir / "refs"
        self.heads_dir = self.ref_dir / "heads"  # stores the references of the branches

        # HEAD file (points to the current branch)
        self.head_file = self.git_dir / "HEAD"

        # .git/index (staging area)
        self.index_file = self.git_dir / "index"

    def init(self) -> bool:
        if self.git_dir.exists():
            return False

        # creating directories
        self.git_dir.mkdir()  # mkdir Creates a new directory at this given path.
        self.object_dir.mkdir()
        self.ref_dir.mkdir()
        self.heads_dir.mkdir()

        # Set HEAD to point to master branch | Create the HEAD file. This tells Git that the current branch is master.
        self.head_file.write_text("ref: refs/heads/master\n")

        # creating an empty index file (staging area)
        self.save_index({})
        # self.index_file.write_text(json.dumps({} , indent=2))

        print(f"Initialized empty Git Repository in {self.git_dir}")

        return True

    def load_index(self) -> Dict[str, str]:
        if not self.index_file.exists():
            return {}

        try:

            return json.loads(self.index_file.read_text())

        except:
            return {}

    def save_index(self, index: Dict[str, str]):
        self.index_file.write_text(json.dumps(index, indent=2))

    def add_file(self, path: str):
        full_path = self.path / path
        if not full_path.exists():
            raise FileNotFoundError(f"Path: {path} not found")

        # Reading the file content
        content = full_path.read_bytes()

        # create the BLOB object from the content
        """
        All file contents in Git are stored as Blob objects, 
        categorized under the common GitObject class.
        """
        blob = Blob(content=content)

        # store the blob object to the .git/Objects file which is basically a database
        blob_hash = self.store_object(blob)

        # update the index to include the file
        index = self.load_index()
        index[path] = blob_hash

        self.save_index(index)

        print(f"Added {path}")

    def add_dir(self, path: str):
        full_path = self.path / path
        if not full_path.exists():
            raise FileNotFoundError(f"Path: {path} not found")

        if not full_path.is_dir():
            raise ValueError(f"{path} is not a directory")

        # recursively traversing the directory
        added_count = 0
        index = self.load_index()
        for file_path in full_path.rglob("*"):
            if file_path.is_file():
                if ".pygit" in file_path.parts:
                    continue
                # create blob object
                content = file_path.read_bytes()
                blob = Blob(content=content)
                blob_hash = self.store_object(blob)

                # update index
                rel_path = str(file_path.relative_to(self.path))

                index[rel_path] = blob_hash
                added_count += 1

        self.save_index(index)

        if added_count > 0:
            print(f"Added {added_count} files from directory {path}")
        else:
            print(f"Directory {path} is already upto date")

    """
    This function, store_object, is the key mechanism for persisting (saving) any Git object (like a Blob, Commit, or Tree) 
    into the Git database on the disk. This is the physical storage layer of your PyGit repository.

    The goal of this function is to take an in-memory object (obj) and 
    save it to the .pygit/objects/ directory using its unique SHA-1 hash as the file path.
    """

    def store_object(self, obj: GitObject):
        obj_hash = obj.hash()
        obj_dir = self.object_dir / obj_hash[:2]
        obj_file = obj_dir / obj_hash[2:]

        if not obj_file.exists():
            obj_dir.mkdir(
                exist_ok=True
            )  # exist_ok=True does not raises error if the file exists
            obj_file.write_bytes(obj.serialize())

        return obj_hash

    def add_path(self, path: str) -> None:
        full_path = (
            self.path / path
        )  # This ensures that regardless of where in the project directory the user executes the command, the program correctly locates the file.

        # first check that full_path exists or not \
        if not full_path.exists():
            raise FileNotFoundError(f"Path: {path} not found")

        """
        now check that the path is file or directory
        if file then simply add it 
        and if it is directory we would be doing some 
        recursion to find all the files and adding them 
        """

        if full_path.is_file():
            self.add_file(path)
        elif full_path.is_dir():
            self.add_dir(path)
        else:
            raise ValueError(f"{path} is neither a file nor a directory")

    """
    in load_object  we are finding the obj_file from the 
    given object hash and deserialising it into 
    appropriate gitobject (tree , commit , blob)
    """

    def load_object(self, object_hash: str) -> GitObject:
        obj_dir = self.object_dir / object_hash[:2]
        obj_file = obj_dir / object_hash[2:]

        if not obj_file.exists():
            raise FileNotFoundError(f"Object {object_hash} not found")

        return GitObject.deserialize(obj_file.read_bytes())

    def create_tree_from_index(self):
        # load the index
        index = self.load_index()

        # handles the edgecase where index can be 0 or null
        if not index:
            tree = Tree()
            return self.store_object(tree)

        dirs = {}
        files = {}

        for file_path, blob_hash in index.items():
            parts = file_path.split("/")

            if (
                len(parts) == 1
            ):  # if thier is only one file which is :- main.py : hash then
                # parts = [main.py] only
                # file is in the root folder
                files[parts[0]] = blob_hash
            else:
                dir_name = parts[0]
                """
                 dirs = {
                 # at this if dir_name not in  dirs:
                              dirs[dir_name] = {}

                 # we initialises 
                  test : {}             
                 }
                """
                if dir_name not in dirs:
                    dirs[dir_name] = {}

                """
                 dirs = {
                   test : {} <- current is this dictionary
                 }
                """
                current = dirs[dir_name]

                """
                suppose in the index there is :- 

                test/test1/test2/hi.txt = ""

                so parts[1:-1] means from test1 to test2 not the file which is hi.txt       
                """
                for part in parts[1:-1]:
                    if part not in current:
                        current[part] = {}

                    current = current[part]

                current[parts[-1]] = blob_hash

        def create_tree_recursive(entries_dict: Dict):
            tree = Tree()

            for name, blob_hash in entries_dict.items():
                if isinstance(blob_hash, str):  # if it is a file :- main.py : hash
                    tree.add_entries(mode="100644", name=name, hash=blob_hash)

                if isinstance(blob_hash, dict):
                    subtree_hash = create_tree_recursive(blob_hash)
                    tree.add_entries(mode="40000", name=name, hash=subtree_hash)

            return self.store_object(tree)

        root_entries = {**files}  # this will decompose all file contents in to one dict

        for dir_name, dir_content in dirs.items():
            root_entries[dir_name] = dir_content

        # creating a tree from root_entries
        return create_tree_recursive(root_entries)

    def get_current_branch(self) -> str:

        if not self.head_file.exists():
            return "master"

        head_content = self.head_file.read_text()

        if head_content.startswith("ref: refs/heads/"):
            return head_content[16:].strip()

        return "HEAD"  # detached HEAD sometimes the head file will directly points to the commit

    """
    this functions is used to return a commit message hash from the current branch 

    so in git :- 

    in the refs/heads/ 
    there is a file which is basically the branches and in those file there is a hash 
    which are the latest commits 
    """

    def get_branch_commit(self, current_branch: str):
        branch_file = self.heads_dir / current_branch

        if branch_file.exists():
            return branch_file.read_text().strip()

        return None

    def set_branch_commit(self, current_branch: str, commit_hash: str):
        branch_file = self.heads_dir / current_branch
        branch_file.write_text(commit_hash)

    def commit(self, message: str, author: str = "PyGit user <user@pygit.com>"):

        # Creating a TREE out of Index (staging area)
        tree_hash = self.create_tree_from_index()

        current_branch = self.get_current_branch()
        parrent_commit = self.get_branch_commit(current_branch=current_branch)

        parent_hashes = [parrent_commit] if parrent_commit else []
        """
         if there is not change and still user is commiting 
         then in real git it has some other logic but in our case 
         we will just check that if index file is empty or not 
        because every time we commit we are clearing the index file
        """

        index = self.load_index()
        if not index:
            print(f"nothing to commit , working tree clean")
            return None

        if parrent_commit:
            parrent_git_commit_obj = self.load_object(parrent_commit)
            parrent_commit_data = Commit.from_content(parrent_git_commit_obj.content)
            if tree_hash == parrent_commit_data.tree_hash:
                print(f"nothing to commit , working tree clean")
                return None

        # creating a commit from the tree_hash
        commit = Commit(
            tree_hash=tree_hash,
            parent_hashes=parent_hashes,
            author=author,
            committer=author,
            message=message,
        )

        commit_hash = self.store_object(commit)

        self.set_branch_commit(current_branch=current_branch, commit_hash=commit_hash)

        self.save_index({})

        print(f"Created commit {commit_hash} on branch {current_branch}")

        return commit_hash

    def get_files_from_tree_resursively(self, tree_hash: str, prefix: str = ""):
        files = set()

        try:
            tree_obj = self.load_object(tree_hash)
            tree = Tree.from_content(tree_obj.content)

            for mode, name, obj_hash in tree.entries:
                full_name = f"{prefix}{name}"
                if mode.startswith("100"):
                    files.add(full_name)
                elif mode.startswith("400"):
                    subtree_files = self.get_files_from_tree_resursively(
                        obj_hash, f"{full_name}/"
                    )
                    files.update(subtree_files)
        except Exception as e:
            print(f"Warning: Could not read tree {tree_hash}: {e}")

        return files

    def restore_tree(self, tree_hash: str, path: str):

        tree_obj = self.load_object(tree_hash)
        tree = Tree.from_content(tree_obj.content)

        for mode, name, obj_hash in tree.entries:
            file_path = path / name
            if mode.startswith("100"):
                blob_obj = self.load_object(obj_hash)
                blob = Blob(blob_obj.content)
                file_path.write_bytes(blob.content)

            elif mode.startswith("400"):
                file_path.mkdir(exist_ok=True)
                self.restore_tree(obj_hash, file_path)

    def restore_working_directory(self, branch: str, files_to_clear: set[str]):
        target_commit_hash = self.get_branch_commit(branch)

        if not target_commit_hash:
            return

        # remove the files that are tracked by the preivious branch
        for rel_path in sorted(files_to_clear):
            file_path = self.path / rel_path
            try:
                if file_path.is_file():
                    file_path.unlink()
            except Exception as e:
                pass

        target_commit_obj = self.load_object(target_commit_hash)
        target_commit = Commit.from_content(target_commit_obj.content)

        if target_commit.tree_hash:
            self.restore_tree(target_commit.tree_hash, self.path)

        self.save_index({})

    """
    function to checkout to new branch
    """

    def checkout(self, branch: str, create_branch: bool):
        # calculated the files to clear from the previous branch
        previous_branch = self.get_current_branch()
        files_to_clear = set()

        try:
            previous_commit_hash = self.get_branch_commit(
                current_branch=previous_branch
            )
            if previous_commit_hash:
                previous_commit_obj = self.load_object(object_hash=previous_commit_hash)
                previous_commit = Commit.from_content(previous_commit_obj.content)
                if previous_commit.tree_hash:
                    files_to_clear = self.get_files_from_tree_resursively(
                        previous_commit.tree_hash
                    )

        except Exception:
            files_to_clear = set()

        branch_file = self.heads_dir / branch  # getting the file in .pygit/refs/heads/

        if not branch_file.exists():
            if (
                create_branch
            ):  # if the branch doesnt exists and stil user is creating he can
                """
                so in this case we create that branch and attach the latest commit
                to it
                """
                # current_branch = self.get_current_branch()
                # current_commit = self.get_branch_commit(current_branch=current_branch)

                if previous_commit_hash:
                    self.set_branch_commit(branch, previous_commit_hash)
                    print(f"Created new branch {branch}")
                else:
                    # if there is no commit we cannot checkout this can be functionally be changed later
                    print("No commits yet cannnot create a branch")
                    return

            else:
                print(f"Branch {branch} not found")
                print(
                    f"Try command 'python main.py checkout -b {branch} to create and switch to the branch"
                )
                return

        self.head_file.write_text(f"ref: refs/heads/{branch}\n")

        # restore the working directory
        self.restore_working_directory(branch, files_to_clear)

        print(f"Switched to branch {branch}")

    def branch(self, branch_name: str, delete: bool = False):
        # delete
        if delete and branch_name:
            branch_file = self.heads_dir / branch_name
            if branch_file.exists():
                branch_file.unlink()
                print(f"Deleted branch {branch_name}")
            else:
                print(f"Branch {branch_name} not found")

            return

        current_branch = self.get_current_branch()
        if branch_name:
            current_commit = self.get_branch_commit(current_branch)
            if current_commit:
                self.set_branch_commit(branch_name, current_commit)
                print(f"Created branch {branch_name}")
            else:
                print(f"No commits yet, cannot create a new branch")
        else:
            branches = []
            for branch_file in self.heads_dir.iterdir():
                if branch_file.is_file() and not branch_file.name.startswith("."):
                    branches.append(branch_file.name)

            for branch in sorted(branches):
                current_marker = "* " if branch == current_branch else "  "
                print(f"{current_marker}{branch}")

    """
    log in git shows the commit history like :- 

    commit c46f1feb5e44cd61231af42df2e1701749a5821d (HEAD -> main, origin/main)
    Author: sambhav dalal <sambhavdalal1@gmail.com>
    Date:   Fri Sep 19 14:05:29 2025 +0530

    some message

    """

    def log(self, max_count: int = 10):
        # get the current branch and its commit hash
        current_branch = self.get_current_branch()
        commit_hash = self.get_branch_commit(current_branch)

        # edge case where ther are no commmits yet
        if not commit_hash:
            print("No commits yet!")
            return

        # now if there is commit hash then we will recursilvly count the commtis
        count = 0
        while commit_hash and count < max_count:
            # create a commit obj
            commit_obj = self.load_object(commit_hash)
            # create the commit
            commit = Commit.from_content(commit_obj.content)

            print(f"commit {commit_hash}")
            print(f"Author: {commit.author}")
            print(f"Date: {ctime(commit.timestamp)}")
            print(f"\n   {commit.message}\n")

            commit_hash = commit.parent_hashes[0] if commit.parent_hashes else None

            count += 1

    def build_index_from_tree(self, tree_hash: str, prefix: str = ""):
        index = {}

        try:
            tree_obj = self.load_object(tree_hash)
            tree = Tree.from_content(tree_obj.content)

            for mode, name, obj_hash in tree.entries:
                full_name = f"{prefix}{name}"
                if mode.startswith("100"):
                    index[full_name] = obj_hash
                elif mode.startswith("400"):
                    sub_index = self.build_index_from_tree(obj_hash, f"{full_name}/")
                    index.update(sub_index)

        except Exception as e:
            print(f"Warning: Could not read tree {tree_hash}: {e}")

        return index

    def get_all_files(self) -> List[Path]:
        files = []

        for item in self.path.rglob("*"):
            if ".pygit" in item.parts:
                continue

            if item.is_file():
                files.append(item)

        return files

    def status(self):
        # what branch we are on
        current_branch = self.get_current_branch()
        print(f"On branch {current_branch}")

        current_commit_hash = self.get_branch_commit(current_branch)
        index = self.load_index()  # index because it is the staging area

        # building the index structure for the latest commit of the current branch
        last_index_files = {}
        if current_commit_hash:
            try:
                commit_obj = self.load_object(current_commit_hash)
                commit = Commit.from_content(commit_obj.content)
                if commit.tree_hash:
                    last_index_files = self.build_index_from_tree(
                        tree_hash=commit.tree_hash
                    )
            except Exception as e:
                last_index_files = {}

        # figuring out the all the files present in the working directory
        working_files = {}  # which is basically the reverse file name -> hash

        for item in self.get_all_files():
            rel_path = str(item.relative_to(self.path))

            try:
                content = item.read_bytes()
                blob = Blob(content)
                working_files[rel_path] = blob.hash()
            except:
                continue

        stage_files = []
        unstaged_files = []
        untracted_files = []
        deleted_files = []
        # what files are staged for commit
        for file_path in set(index.keys() | set(last_index_files.keys())):
            index_hash = index.get(file_path)
            last_index = last_index_files.get(file_path)

            if index_hash and not last_index:
                stage_files.append(("new file", file_path))
            elif index_hash and last_index and index_hash != last_index:
                stage_files.append(("modified", file_path))
        if stage_files:
            print(f"\nChanges to be committed:")
            for stage_status, file_path in sorted(stage_files):
                print(f"   {stage_status}: {file_path}")

        # now showing unstage file :- that are modifies but not staged
        for file_path in working_files:
            if file_path in index:
                if working_files[file_path] != index[file_path]:
                    unstaged_files.append(file_path)

        if unstaged_files:
            print(f"\nChanges not staged for commit:")
            for file_path in sorted(unstaged_files):
                print(f"   modified: {file_path}")

        # what are the files that are untracted :- completely new files that git does not know about
        for file_path in working_files:
            if file_path not in index and file_path not in last_index_files:
                untracted_files.append(file_path)

        if untracted_files:
            print(f"\nUntracted Files:")
            for file_path in sorted(untracted_files):
                print(f"   {file_path}")

        # what files have been deleted
        for file_path in index:
            if file_path not in working_files:
                deleted_files.append(file_path)

        if deleted_files:
            print(f"\nDeleted Files:")
            for file_path in sorted(deleted_files):
                print(f"   deleted: {file_path}")

        if (
            not stage_files
            and not unstaged_files
            and not deleted_files
            and not untracted_files
        ):
            print("\n Nothing to commit , working tree clean")
