from __future__ import annotations
import hashlib
import zlib
from time import time
from typing import List, Tuple

"""
the reason why we are creating a centralised class GitObject because
in git there are basically 4 types of object :-
1. BLOB (Byte Large Object)
2. Commits 
3. Trees
4. Tags

so in these there are certain amount of same operations like hasing into 256SHA etc so thats why for 
all these we are making a comman class.
"""


class GitObject:
    def __init__(self, obj_type: str, content: bytes):
        self.type = obj_type
        self.content = content

    """
    Purpose: This method generates the unique, 40-character SHA-1 hash that serves as the object's ID in the Git database.

    The Format: Git objects are always hashed by taking the following three parts, concatenating them, and then hashing the whole thing:

    Type: The object's type (e.g., blob).

    Size: The size of the raw content in bytes (e.g., 123).

    Null Byte: A single null character (\0) to separate the header from the content.

    Content: The object's raw data.

    The Code:

    header = f"{self.type} {len(self.content)}\0".encode(): Creates the header string (e.g., "blob 56\0"), and converts it to bytes (.encode()).

    hashlib.sha1(header + self.content).hexdigest(): Concatenates the header bytes and the content bytes, computes the SHA-1 hash, and returns it as a hex string.
    """

    def hash(self) -> str:
        # f(<type> <size>\0<content>)
        header = f"{self.type} {len(self.content)}\0".encode()

        return hashlib.sha1(header + self.content).hexdigest()

    """
       Purpose: Prepares the Git object for storage in the .pygit/objects directory.

        Process:

      -> It creates the exact same header as in hash().
      -> It concatenates the header and the raw content (header + self.content).
      -> It compresses the resulting data using zlib.compress().

        The output (bytes) is what is actually written to the file in the object database.
    """

    def serialize(self) -> bytes:
        header = f"{self.type} {len(self.content)}\0".encode()
        return zlib.compress(header + self.content)

    """
    Purpose: Takes the compressed data read from a file on disk and turns it back into a working GitObject instance.

    @classmethod: This is a class method, meaning it operates on the class (cls) rather than a specific instance. It's used here because we need to construct a new instance of the class (or its subclass) using the data.

    Process:

    -> zlib.decompress(data): Decompresses the data read from the object file.
    -> null_idx = decompressed.find(b"\0"): Locates the null byte (\0) that separates the header from the content.
    -> header = decompressed[:null_idx]: Extracts the header (e.g., "blob 56").
    -> content = decompressed[null_idx + 1 :]: Extracts the raw content.
    -> obj_type , _ = header.split(" "): Splits the header to get the object type (e.g., "blob").
    -> return cls(obj_type , content): Uses the object type and content to create and return a new GitObject instance.
    """

    @classmethod
    def deserialize(cls, data: bytes) -> GitObject:
        decompressed = zlib.decompress(data)

        null_idx = decompressed.find(b"\0")

        header = decompressed[:null_idx].decode()

        content = decompressed[null_idx + 1 :]

        obj_type, _ = header.split(" ")

        return cls(obj_type, content)


class Blob(GitObject):
    def __init__(self, content: bytes):
        super().__init__("blob", content)

    def get_content(self) -> bytes:
        return self.content


"""
A Tree in Git is the representation of a directory.

It contains entries for:

* files (as blobs)
* nested directories (as subtrees)
"""


class Tree(GitObject):
    """
    entries: List[Tuple[str , str , str] :-

    | field      | meaning                 | example                                      |
    | ---------- | ----------------------- | -------------------------------------------- |
    | `mode`     | permissions / type      | `"100644"` for file, `"40000"` for directory |
    | `name`     | filename                | `"main.py"`, `"src"`                         |
    | `obj_hash` | SHA-1 hash of blob/tree | `"ab12cd34ef56..."` (40 hex chars)           |

    """

    def __init__(self, entries: List[Tuple[str, str, str]] = None):
        self.entries = entries or []
        content = self._serialize_entries()
        super().__init__(obj_type="tree", content=content)

    """
      the purpose of this _serialize_entries() function is that the tree is 
      getting the entries in the form of List of Tuples.
      so what we do is 
    """

    def _serialize_entries(self) -> bytes:
        content = b""
        # Why we sort the entries :- The tree object always produces the SAME hash for the SAME directory contents.
        for mode, name, obj_hash in sorted(self.entries):
            content += f"{mode} {name}\0".encode()
            # Tree objects store SHA-1 hashes in raw 20-byte binary form, not as hex strings.
            # Convert the 40-character hex hash into 20 raw bytes for correct Git tree format.
            content += bytes.fromhex(obj_hash)

        return content

    """
     this add_entries() function adds any additional entry
     and serializes the content because of the new entry addition
    """

    def add_entries(self, mode: str, name: str, hash: str):
        self.entries.append((mode, name, hash))
        self.content = self._serialize_entries()

    """
      This function:
        Reads a raw Git tree object (binary data)
        For each entry:

        -> Read mode and name until \0
        -> Read the 20-byte SHA1 that follows
        -> Convert that SHA1 to hex
        -> Append tuple (mode, name, hash)
        -> Returns a Tree object containing all entries.
    """

    @classmethod
    def from_content(cls, content: bytes) -> Tree:
        tree = cls()  # creating an empty tree

        i = 0  # initializing a pointer

        while i < len(content):
            null_idx = content.find(b"\0", i)

            if null_idx == -1:
                break

            mode_name = content[i:null_idx].decode()
            mode, name = mode_name.split(
                " ", 1
            )  # split by space like the first space only after that dont
            obj_hash = content[
                null_idx + 1 : null_idx + 21
            ].hex()  # it is from null_index + 1 which is the element after \0 to null_index + 21 which is the end of 20 char hash
            tree.entries.append((mode, name, obj_hash))

            i = null_idx + 21

        return tree


"""
A Commit Class
"""


class Commit(GitObject):
    def __init__(
        self,
        tree_hash: str,
        parent_hashes: List[str],
        author: str,
        committer: str,
        message: str,
        timestamp: int = None,
    ):
        self.tree_hash = tree_hash
        self.parent_hashes = parent_hashes
        self.author = author
        self.committer = committer
        self.message = message
        self.timestamp = timestamp or int(time())

        content = self._serialize_commit()
        super().__init__(obj_type="commit", content=content)

    def _serialize_commit(self):
        """
        so the commit structure in git is like :-
        tree_hash
        [parent hashes]
        author timestamp
        committer timestamp
        ""
        message
        """

        lines = [f"tree {self.tree_hash}"]

        for parent in self.parent_hashes:
            lines.append(f"parent {parent}")

        lines.append(f"author {self.author} {self.timestamp} +0000")
        lines.append(f"committer {self.committer} {self.timestamp} +0000")
        lines.append("")
        lines.append(self.message)

        return "\n".join(lines).encode()

    @classmethod
    def from_content(cls, content: bytes) -> Commit:
        lines = content.decode().split("\n")  # extractinf the lines and spliting them

        # initialising the variables
        tree_hash = None
        parent_hashes = []
        author = None
        committer = None
        message_start_index = 0

        # extracting from lines
        for i, line in enumerate(lines):
            if line.startswith("tree "):
                tree_hash = line[5:]
            elif line.startswith("parent "):
                parent_hashes.append(line[7:])
            elif line.startswith("author "):
                author_parts = line[7:].rsplit(" ", 2)
                author = author_parts[0]
                timestamp = int(author_parts[1])
            elif line.startswith("committer "):
                committer_parts = line[10:].rsplit(" ", 2)
                committer = committer_parts[0]
                timestamp = int(committer_parts[1])
            elif line == "":
                message_start_index = i + 1
                break

        message = "\n".join(lines[message_start_index:])

        commit = cls(tree_hash, parent_hashes, author, committer, message, timestamp)
        return commit
