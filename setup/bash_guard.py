"""Early refusal for a small literal shell grammar. Never evaluate shell text."""
from pathlib import Path
import re
import shlex

READ = {"cat", "grep", "egrep", "fgrep", "rg", "head", "tail", "ls", "pwd", "wc",
        "echo", "printf", "test", "true", "false", "more", "diff"}
WRITE = {"tee", "sed", "perl", "cp", "mv", "rm", "ln", "truncate", "chmod", "touch"}
SEPARATORS = {";", "&&", "||", "|"}


def guard_bash(command, cwd, protected, kind):
    root = Path.cwd()
    directory = Path(cwd).resolve()
    directory.relative_to(root)
    if not isinstance(command, str) or not command or len(command) > 16384:
        raise ValueError("invalid Bash command")
    if re.search(r"[\n\r`]|\$(?:[\w{(@*?!#$-])", command):
        raise ValueError("ambiguous Bash expansion or multiline command")
    lexer = shlex.shlex(command, posix=True, punctuation_chars=True)
    lexer.whitespace_split = True
    lexer.commenters = ""
    words = list(lexer)
    controls = {n.casefold() for n in protected}

    def destination(raw):
        if any(c in raw for c in "*?[]{}~"):
            raise ValueError("ambiguous Bash destination")
        absolute = directory/raw
        if absolute.is_symlink():
            raise ValueError("refuse linked destination")
        path = absolute.resolve().relative_to(root)
        name = str(path).casefold()
        if (not path.parts or path.parts[0].casefold() in (".git", ".compass")
                or kind(str(path)) or kind(str(path/"_")) or name in controls
                or any(n.startswith(name+"/") for n in controls)):
            raise ValueError(f"{path}:1 protected path")

    def inspect(args, separator):
        nonlocal directory
        if not args:
            return
        tool, *rest = args
        if tool == "cd":
            if len(rest) != 1 or separator != "&&" or not (directory/rest[0]).is_dir():
                raise ValueError("ambiguous Bash working directory")
            directory = (directory/rest[0]).resolve()
            directory.relative_to(root)
            return
        if tool in READ or args in (["npm","test"], ["npm","run","test"], ["go","test","./..."],
                                    ["cargo","test"], ["python3","-m","pytest"], ["pytest"]):
            return
        if tool == "git" and rest:
            if rest[0] in ("status", "diff", "log", "show", "ls-files"):
                return
            if rest[0] in ("checkout", "restore", "rm", "mv"):
                if "--" in rest:
                    rest = rest[rest.index("--")+1:]
                else:
                    rest = rest[1:]
                if not rest or any(x.startswith("-") for x in rest):
                    raise ValueError("ambiguous Git write scope")
                for item in rest:
                    destination(item)
                if args[1] == "checkout" and "--" not in args:
                    raise ValueError("ambiguous Git checkout scope")
                return
        if tool not in WRITE:
            raise ValueError("ambiguous Bash command, cannot verify write scope")
        if tool in ("sed", "perl") and not any(re.match(r"^-[a-zA-Z]*i", x) for x in rest):
            raise ValueError("ambiguous script, cannot verify write scope")
        if any(x.startswith(("-t", "--target-directory")) for x in rest):
            raise ValueError("ambiguous Bash target directory")
        operands = rest[rest.index("--")+1:] if "--" in rest else [x for x in rest if not x.startswith("-")]
        if not operands:
            raise ValueError("missing Bash destination")
        # BSD sed consumes the empty backup suffix as an option argument.
        if tool == "sed" and rest[:2] == ["-i", ""] and operands[:1] == [""]:
            operands = operands[1:]
        if tool == "cp":
            operands = operands[-1:]
        for item in operands:
            destination(item)

    args = []
    tokens = iter(words)
    for word in tokens:
        if word in SEPARATORS:
            inspect(args, word)
            args = []
        elif word in (">", ">>", "&>", "&>>", ">|"):
            target = next(tokens, None)
            if not target or target in SEPARATORS:
                raise ValueError("missing redirect destination")
            destination(target)
        elif word == "<":
            if not next(tokens, None):
                raise ValueError("missing input path")
        elif re.fullmatch(r"[();<>|&]+", word):
            raise ValueError("ambiguous Bash operator")
        else:
            args.append(word)
    inspect(args, None)
