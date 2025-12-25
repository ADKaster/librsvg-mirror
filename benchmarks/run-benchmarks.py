#!/usr/bin/env python3

import os
import tempfile
import requests
from subprocess import check_call, check_output, CalledProcessError
from typing import TextIO

# Benchmark name, Directory with SVGs to render
BENCHMARKS = [
    ["hicolor-apps", "./hicolor-apps"],
    ["symbolic-icons", "../tests/fixtures/reftests/adwaita"],
]
METRICS_URL = "https://librsvg-metrics.fly.dev/api/metrics/"
PATH_TO_RSVG_BENCH = "../target/release/rsvg-bench"


def parse_massif_file(file: TextIO):
    """ parse the massif output file for metrics"""
    fields = ["time", "mem_heap_B", "mem_heap_extra_B", "mem_stacks_B"]
    snapshot_id = -1
    memory = {}
    for line in file.readlines():
        if line.startswith("snapshot="):
            snapshot_id = line.removeprefix("snapshot=")
            memory[snapshot_id] = {}

        for field in fields:
            if line.startswith(f"{field}="):
                memory[snapshot_id][field] = int(line.removeprefix(f"{field}="))

    for entry in memory.values():
        entry["mem_total"] = entry["mem_heap_B"] + entry["mem_heap_extra_B"] + entry["mem_stacks_B"]

    peak = max(memory.values(), key=lambda x: x["mem_total"])
    return {
        "mem_total": peak["mem_total"],
        "mem_heap_B": peak["mem_heap_B"],
        "mem_heap_extra_B": peak["mem_heap_extra_B"],
        "mem_stacks_B": peak["mem_stacks_B"],
    }


def parse_cachegrind_file(file: TextIO):
    """ parse the cachegrind output file for metrics"""
    keys, values = None, None
    for line in file.readlines():
        line = line.strip()
        if line.startswith("events: "):
            keys = line.removeprefix("events: ").split(" ")
        if line.startswith("summary: "):
            values = line.removeprefix("summary: ").split(" ")

    if keys is None or values is None:
        raise Exception("Couldn't parse cachegrind file, event names or summary metrics not found")

    return {k: v for k, v in zip(keys, values)}


def get_commit_details():
    """ Get commit details on which benchmarking is run """
    if os.environ.get("CI_COMMIT_SHA") and os.environ.get("CI_COMMIT_TIMESTAMP"):
        return {
            "commit": os.environ["CI_COMMIT_SHA"],
            "time": os.environ["CI_COMMIT_TIMESTAMP"]
        }

    commit_hash = check_output(["git", "show", "--format=%cI"]).strip()
    commit_time = check_output(["git", "show", "--format=%H"]).strip()
    return {
        "commit": str(commit_hash),
        "time": str(commit_time)
    }


def submit_metrics(data):
    token = os.environ["METRICS_TOKEN"]
    response = requests.post(METRICS_URL, json=data, headers={"Authorization": f"Token {token}"})
    response.raise_for_status()


def run_with_tool(tool, directory, output_path):
    command = ["valgrind", f"--tool={tool}", f"--{tool}-out-file={output_path}", PATH_TO_RSVG_BENCH, directory]
    check_call(command)


def check_working_tree():
    cmd = ["git", "diff-index", "--quiet", "HEAD"]
    try:
        check_call(cmd)
    except CalledProcessError as e:
        print("git working tree not clean, exiting.")
        raise e


def run_benchmark(name, directory):
    metrics = get_commit_details()
    metrics["name"] = name

    with tempfile.NamedTemporaryFile("r+") as file:
        run_with_tool("cachegrind", directory, file.name)
        metrics |= parse_cachegrind_file(file)

    with tempfile.NamedTemporaryFile("r+") as file:
        run_with_tool("massif", directory, file.name)
        metrics |= parse_massif_file(file)

    submit_metrics(metrics)


def main():
    check_working_tree()
    for name, directory in BENCHMARKS:
        run_benchmark(name, directory)


if __name__ == "__main__":
    main()
