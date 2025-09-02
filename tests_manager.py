import argparse
import json
import os
import sys
from pathlib import Path
import re
from datetime import datetime

import pyperclip

VERSION = "v21C"
MODEL = "doubao-seed-1.6-thinking-250715"
TEST_VERSION_INDEX_PATH = Path("/home/jbkzhang/code_eval_pipeline/swebench_claude_code/test_version_index")
TEST_VERSION_INDEXES = [os.path.splitext(os.path.basename(path))[0] for path in TEST_VERSION_INDEX_PATH.glob("*")]
DUMP = True

def get_tests(version: str) -> list[str]:
    with open(TEST_VERSION_INDEX_PATH / f"{version}.json") as f:
        tests = json.load(f)
    return sorted(tests)  # Run tests in sorted order for ease of logging into excel

def multiline_input(prompt: str) -> str:
    print(prompt)
    text = sys.stdin.read()
    return text

def parse_exit_output() -> tuple[str, str] | None:
    text = multiline_input("Text: (Ctrl+D to end text.)\n")
    pattern = r'instance_id:\s*(.*)'
    match = re.search(pattern, text)
    instance_id = None
    if match:
        instance_id = match.group(1).strip()
    
    pattern = r"I\):\s*(.*)"
    match = re.search(pattern, text)
    duration = None
    if match:
        duration = match.group(1).strip()
    
    if instance_id and duration:
        return instance_id, duration
    else:
        return None

def dict_to_excel_format(save_dict: dict) -> str:
    return "\n".join([str(v) if v is not None else "" for v in save_dict.values()])

def dump_text(text: str):
    if not DUMP:
        return
    path = Path.cwd() / ("dumps")
    path.mkdir(parents=True, exist_ok=True)
    timestamp = datetime.now().strftime("%Y-%m-%d_%H:%M:%S")
    with open(path / timestamp) as dump:
        dump.write(text + "\n")
    

def main(args):
    def action_cur():
        print(f"{curr_index+1} {tests[curr_index]}")
        print(f"bash start.sh {tests[curr_index]} {args.model}")

    def action_save_manual():
        nonlocal tests, save_dict
        instance_id = input("instance_id: ").strip()
        if instance_id in tests:
            if save_dict[instance_id] is None:
                save_dict[instance_id] = input("Execution time (API): ").strip()
            else:
                print("instance_id already in save_dict!")
        else:
            print("Invalid instance id.")
    
    def action_save_auto():
        nonlocal tests, save_dict
        if (ret := parse_exit_output()) is not None:
            instance_id, duration = ret
        else:
            print("Could not parse text!")
            return
        if instance_id in tests:
            if save_dict[instance_id] is None:
                save_dict[instance_id] = duration
                print(f"Saved {instance_id}: {duration}")
            else:
                print("instance_id already in save_dict!")
        else:
            print("Invalid instance id.")
    
    def action_show():
        nonlocal curr_index, tests, save_dict
        print(f"Procceded to: i={curr_index+1} {tests[curr_index]}")
        print("save_dict:")
        for k, v in save_dict.items():
            print(f"{v}")

    def action_skip():
        nonlocal tests, curr_index
        instance_id = input("skip to instance_id: ").strip()
        if instance_id in tests:
            curr_index = tests.index(instance_id)
        else:
            print("Invalid instance id.")
    
    print(f"Test version: {args.version}")
    print(f"Model name: {args.model}")
    tests = get_tests(args.version)
    curr_index = 0
    save_dict = {test: None for test in tests}

    while True:
        inpt = input(">> ").strip()
        if inpt in ["cur", "curr", "c"]:
            # Prints which test should currently be running and a command to run it.
            action_cur()
        elif inpt in ["next", "n"]:
            # Proceed to the next test and returns a command to run it.
            curr_index += 1
            action_cur()
        elif inpt in ["prev", "p"]:
            # Proceed to the previous test and returns a command to run it.
            curr_index -= 1
            action_cur()
        elif inpt == "skip":
            # Skip test execution to a particular instance_id.
            action_skip()
        elif inpt == "skipn":
            # Skip test execution to a particular index.
            curr_index = int(input("Skip to index: ")) - 1

        elif inpt in ["save", "s"]:
            # Save the stats of an instance after exiting the sessison.
            action_save_auto()
        elif inpt == "save manual":
            # Manually enter the stats of an instance after exiting the sessison.
            action_save_manual()
        elif inpt == "show":
            # Show the current test and the saved stats dictionary.
            action_show()
        elif inpt in ["copy", "cp"]:
            # Copy the stats dictionay to the clipboard in a excel-friendly form.
            pyperclip.copy(dict_to_excel_format(save_dict))
        
        elif inpt in ["clear", "clr"]:
            # show and clear the index and stats dictionary.
            action_show()
            curr_index = 0
            save_dict = {}
        elif inpt in ["exit", "exit()"]:
            # show and Exit the program.
            action_show()
            break
        else:
            print("Command not found.")

if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument('-v', '--version', default="v21C", choices=TEST_VERSION_INDEXES,
        help='Test version (v1, v21C...)')
    parser.add_argument('-m', '--model', default="claude-sonnet-4-20250514-fast",
        help='The full of name of model running.')
    args = parser.parse_args()
    globals_list = globals()
    if "VERSION" in globals_list and VERSION:
        args.version = VERSION
    if "MODEL" in globals_list and MODEL:
        args.model = MODEL
    
    print("Tracker for manual execution of SWE-bench + Claude Code.")
    print("Actions: (cur, next, prev, skip, skipn), (save, save manual, show, copy), (clear, exit)")
    main(args)