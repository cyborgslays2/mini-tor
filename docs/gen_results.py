"""Re-measure everything the report quotes. Run from the repo root:  python docs/gen_results.py"""
import json, sys, os
sys.path.insert(0, os.getcwd())
import mini_tor as m

net = m.Net()
size = m.atk_size(net)["bytes_seen_per_hop"]
timing = m.atk_timing(net, n=40, trials=20)["results"]
bench = m.bench(net, runs=30)
json.dump({"size": size, "timing": timing, "bench": bench}, open("docs/results.json", "w"), indent=1)
print("docs/results.json written")
