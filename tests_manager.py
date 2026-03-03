import argparse
import json
import os
import sys
from pathlib import Path
import re
from datetime import datetime
from termcolor import colored

import pyperclip

VERSION = "v21C"
MODEL = "claude-opus-4-1-20250805-slow"
TEST_VERSION_INDEX_PATH = Path("/home/julianzbk/code_eval_pipeline/swebench_claude_code/test_version_index")
TEST_VERSION_INDEXES = [os.path.splitext(os.path.basename(path))[0] for path in TEST_VERSION_INDEX_PATH.glob("*")]
DUMP = True
ALLOW_SEND_CLIPBOARD = True

def warning(msg: str):
    print(colored(msg, "red"))

def get_tests(version: str) -> list[str]:
    with open(TEST_VERSION_INDEX_PATH / f"{version}.json") as f:
        tests = json.load(f)
    return sorted(tests)  # Run tests in sorted order for ease of logging into excel

def multiline_input(prompt: str) -> str:
    print(prompt)
    text = sys.stdin.read()
    return text

def dict_to_excel_format(stats_dict: dict) -> str:
    return "\n".join([str(v) if v is not None else "" for v in stats_dict.values()])

def send_to_clipboard(text: str):
    if ALLOW_SEND_CLIPBOARD:
        pyperclip.copy(text)

def dump_text(text: str):
    if not DUMP:
        return
    path = Path(__file__).resolve().parent / ("dumps")
    path.mkdir(parents=True, exist_ok=True)
    timestamp = datetime.now().strftime("%Y-%m-%d_%H:%M:%S")
    with open(path / timestamp, "w") as dump:
        dump.write(text + "\n")
    print("Dumped to file:", path)

def load_dump(path: Path, stats_dict: dict, state_header: tuple[str, str] = None) -> dict:
    if not path.exists():
        path = Path(__file__).resolve().parent / ("dumps") / path.name
    with open(path, "r") as dump:
        lines = [line.strip() for line in dump.readlines()]
        if state_header is not None:
            assert state_header[0] in lines[0], "State header 0 (Test version) not found!"
            assert state_header[1] in lines[1], "State header 1 (Model name) not found!"
        assert "stats_dict:" in lines[2], "Header stats_dict not found!"
        keys = list(stats_dict.keys())
        for i in range(len(keys)):
            if (line := lines[i + 3]):
                stats_dict[keys[i]] = line
            else:
                stats_dict[keys[i]] = None
        return stats_dict
    

def main(args):
    def action_cur():
        print(f"{curr_index+1} {tests[curr_index]}")
        cmd = f"bash start.sh {tests[curr_index]} {args.model}"
        print(colored(cmd, "green"))
        send_to_clipboard(cmd)

    def action_save_manual():
        nonlocal tests, stats_dict
        instance_id = input("instance_id: ").strip()
        if instance_id in tests:
            if stats_dict[instance_id] is None:
                stats_dict[instance_id] = input("Execution time (API): ").strip()
            else:
                warning("instance_id already in stats_dict!")
        else:
            warning("Invalid instance id.")
    
    def parse_exit_output() -> tuple[str, str] | None:
        nonlocal args
        text = multiline_input("Text: (Ctrl+D to end text.)")
        pattern = r'instance_id:\s*(.*)'
        match = re.search(pattern, text)
        instance_id = None
        if match:
            instance_id = match.group(1).strip()
        
        pattern = r"I\):\s*(.*)"    # Whole line: Total duration (API): 6m 66.6s
        match = re.search(pattern, text)
        duration = None
        if match:
            duration = match.group(1).strip()
        
        pattern = r'model_name:\s*(.*)'
        match = re.search(pattern, text)
        if match:
            model_name = match.group(1).strip()
            print(model_name)
            if model_name != args.model:
                warning("Wrong model!")
                return None
        
        if instance_id and duration:
            return instance_id, duration
        else:
            return None
    
    def action_save_auto():
        nonlocal tests, stats_dict
        if (ret := parse_exit_output()) is not None:
            instance_id, duration = ret
        else:
            warning("Could not parse text!")
            return
        if instance_id in tests:
            if stats_dict[instance_id] is None:
                stats_dict[instance_id] = duration
                print(colored(f"Saved {instance_id}: {duration}", "green"))
            else:
                warning("instance_id already in stats_dict!")
        else:
            warning("Invalid instance id.")
    
    def action_show():
        nonlocal curr_index, tests, stats_dict
        print(f"Procceded to: i={curr_index+1} {tests[curr_index]}")
        print("stats_dict:")
        for k, v in stats_dict.items():
            print(f"{v}")

    def action_skip():
        nonlocal tests, curr_index
        instance_id = input("skip to instance_id: ").strip()
        if instance_id in tests:
            curr_index = tests.index(instance_id)
        else:
            warning("Invalid instance id.")
    
    def action_skipn(n: int):
        nonlocal curr_index
        curr_index = n
        if curr_index >= len(tests):
            raise ValueError
    
    print(f"Test version: {args.version}")
    print(f"Model name: {args.model}")
    tests = get_tests(args.version)
    curr_index = 0
    stats_dict = {test: None for test in tests}

    while True:
        if curr_index == len(tests) - 1:
            print(colored("Test set finished!", "yellow"))
        inpt = input(">> ").strip()
        if inpt in ["cur", "curr", "c"]:
            # Prints which test should currently be running and sends a command to run it to the clipboard.
            action_cur()
        elif inpt in ["next", "n"]:
            # Proceed to the next test and sends a command to run it to the clipboard.
            curr_index += 1
            if curr_index < len(tests):
                action_cur()
            else:
                warning("Invalid index!")
                curr_index -= 1
        elif inpt in ["prev", "p"]:
            # Proceed to the previous test and returns a command to run it.
            curr_index -= 1
            if curr_index >= 0:
                action_cur()
            else:
                warning("Invalid index!")
                curr_index += 1
        elif inpt == "skip":
            # Skip test execution to a particular instance_id.
            action_skip()
        elif inpt == "skipn":
            # Skip test execution to a particular index.
            old_index = curr_index
            try:
                action_skipn(int(input("Skip to index: ")) - 1)
            except ValueError:
                warning("Invalid index!")
                curr_index = old_index
        elif "skipn" in inpt:
            old_index = curr_index
            try:
                action_skipn(int(inpt.split(" ")[1]) - 1)
            except ValueError:
                warning("Invalid index!")
                curr_index = old_index
        
        elif inpt == "get":
            instance_id = input("instance_id: ").strip()
            if instance_id in tests:
                cmd = f"bash start.sh {instance_id} {args.model}"
                print(colored(cmd, "red"))
                send_to_clipboard(cmd)
            else:
                warning("Invalid instance id.")
        
        elif inpt == "model":
            print(f"Model name: {args.model}")
        elif inpt == "chmodel":
            model_name = input("Model Name: ").strip()
            MODEL = model_name
            args.model = model_name
            print(colored("New model:", "red"), model_name)
        
        elif inpt in ["save", "s"]:
            # Save the stats of an instance after exiting the sessison.
            action_save_auto()
        elif inpt in ["save manual", "sman"]:
            # Manually enter the stats of an instance after exiting the sessison.
            action_save_manual()
        elif inpt == "show":
            # Show the current test and the saved stats dictionary.
            action_show()
        elif inpt in ["copy", "cp"]:
            # Copy the stats dictionay to the clipboard in a excel-friendly form.
            send_to_clipboard(dict_to_excel_format(stats_dict))
        elif inpt == "dump":
            # Dump the contents of stats dictionary in a excel-friendly form.
            state_header = f"Test version: {args.version}\nModel name: {args.model}\n"
            dump_text(state_header + "stats_dict:\n" + dict_to_excel_format(stats_dict))
        elif inpt == "load":
            try:
                path = os.path.expanduser(Path(input("Dump path: ").strip()))
                stats_dict = load_dump(Path(path), stats_dict, (args.version, args.model))
                print(stats_dict)
            except FileNotFoundError:
                warning("Dump path not found!")
        
        elif inpt in ["clear", "clr"]:
            # clear the stats dictionary.
            action_show()
            stats_dict = {}
        elif inpt in ["reset", "rst"]:
            # reset the test execution index.
            action_show()
            curr_index = 0
        elif inpt in ["exit", "exit()"]:
            # show and Exit the program.
            action_show()
            break
        else:
            warning("Command not found.")

if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument('-v', '--version', default=None, choices=TEST_VERSION_INDEXES,
        help='Test version (v1, v21C...)')
    parser.add_argument('-m', '--model', default=None,
        help='The full of name of model running.')
    args = parser.parse_args()
    globals_list = globals()
    if "VERSION" in globals_list and VERSION and args.version is None:
        args.version = VERSION
    if "MODEL" in globals_list and MODEL and args.model is None:
        args.model = MODEL
    
    print("Tracker for manual execution of SWE-bench + Claude Code.")
    print("Actions: (cur, next, prev, skip, skipn), (save, save manual, show, copy), (clear, exit)")
    main(args)
