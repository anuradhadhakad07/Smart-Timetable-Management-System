import json
import sys
import time
from collections import defaultdict
from typing import Any, Dict, List, Optional, Set, Tuple

from ortools.sat.python import cp_model


def pre_validate(data: Dict[str, Any]) -> List[str]:
    reasons: List[str] = []
    assignments = data.get("assignments", [])
    if not assignments:
        reasons.append("No course assignments were provided for the selected sections.")
        return reasons

    sections = {s["id"]: s for s in data.get("sections", [])}
    subjects = {s["id"]: s for s in data.get("subjects", [])}
    faculty_map = {f["id"]: f for f in data.get("faculty", [])}
    rooms = data.get("rooms", [])
    time_slots = data.get("timeSlots", [])

    active_slots = [
        (ts["day"], ts["periodNumber"])
        for ts in time_slots
        if not ts.get("isBreak", False) and not ts.get("isHoliday", False)
    ]
    if not active_slots:
        reasons.append("No active teaching time slots are configured (all slots are breaks or holidays).")
        return reasons

    fac_avail = {
        (a["facultyId"], a["day"], a["periodNumber"]): a["status"]
        for a in data.get("facultyAvailability", [])
    }
    room_avail = {
        (a["roomId"], a["day"], a["periodNumber"]): a["isAvailable"]
        for a in data.get("roomAvailability", [])
    }

    active_set = set(active_slots)
    faculty_periods_needed: Dict[int, int] = defaultdict(int)
    section_periods_needed: Dict[int, int] = defaultdict(int)

    for asgn in assignments:
        sec = sections.get(asgn["sectionId"])
        subj = subjects.get(asgn["subjectId"])
        fac = faculty_map.get(asgn["facultyId"])
        if not sec or not subj or not fac:
            reasons.append(f"Assignment {asgn.get('id')} references missing section, subject, or faculty.")
            continue

        ppw = int(subj["periodsPerWeek"])
        block = max(1, int(subj.get("blockSize", 1)))
        faculty_periods_needed[fac["id"]] += ppw
        section_periods_needed[sec["id"]] += ppw

        compat_rooms = [
            r
            for r in rooms
            if r["type"] == subj["requiredRoomType"] and int(r["capacity"]) >= int(sec["strength"])
        ]
        if not compat_rooms:
            reasons.append(
                f"No {subj['requiredRoomType']} with capacity >= {sec['strength']} exists for {sec['name']} ({subj['code']})."
            )

        if block > 1:
            valid_block_found = False
            for d, p in active_slots:
                if all((d, p + offset) in active_set for offset in range(block)):
                    if all(
                        fac_avail.get((fac["id"], d, p + offset), "AVAILABLE") != "UNAVAILABLE"
                        for offset in range(block)
                    ):
                        if any(
                            all(room_avail.get((r["id"], d, p + offset), True) for offset in range(block))
                            for r in compat_rooms
                        ):
                            valid_block_found = True
                            break
            if not valid_block_found and compat_rooms:
                reasons.append(
                    f"No {block}-period consecutive block (without crossing a break) is available for {sec['name']} - {subj['code']} with {fac['name']}."
                )

    for fac_id, needed in faculty_periods_needed.items():
        fac = faculty_map[fac_id]
        max_week = int(fac.get("maxPeriodsPerWeek", 18))
        if needed > max_week:
            reasons.append(
                f"{fac['name']} is assigned {needed} periods/week, exceeding their weekly limit of {max_week}."
            )
        avail_count = sum(
            1
            for d, p in active_slots
            if fac_avail.get((fac_id, d, p), "AVAILABLE") != "UNAVAILABLE"
        )
        if needed > avail_count:
            reasons.append(
                f"{fac['name']} needs {needed} teaching periods, but only has {avail_count} available slot(s)."
            )

    for sec_id, needed in section_periods_needed.items():
        sec = sections[sec_id]
        if needed > len(active_slots):
            reasons.append(
                f"Section {sec['name']} requires {needed} periods/week, but only {len(active_slots)} teaching slots exist."
            )

    return reasons


def compute_schedule_metrics(
    entries: List[Dict[str, Any]],
    active_slots: List[Tuple[str, int]],
    rooms: List[Dict[str, Any]],
    faculty_map: Dict[int, Dict[str, Any]],
    fac_avail: Dict[Tuple[int, str, int], str],
    solve_ms: int,
    objective_val: int,
    total_sessions: int,
) -> Dict[str, Any]:
    preferred_used = sum(
        1
        for e in entries
        if fac_avail.get((e["facultyId"], e["day"], e["periodNumber"])) == "PREFERRED"
    )

    # Student gaps: isolated empty slots between first and last occupied period on a day
    sec_day_periods: Dict[Tuple[int, str], List[int]] = defaultdict(list)
    fac_day_counts: Dict[Tuple[int, str], int] = defaultdict(int)
    for e in entries:
        sec_day_periods[(e["sectionId"], e["day"])].append(e["periodNumber"])
        fac_day_counts[(e["facultyId"], e["day"])] += 1

    student_gaps = 0
    active_by_day: Dict[str, List[int]] = defaultdict(list)
    for d, p in active_slots:
        active_by_day[d].append(p)

    for (sec_id, d), ps in sec_day_periods.items():
        if len(ps) < 2:
            continue
        min_p, max_p = min(ps), max(ps)
        occ = set(ps)
        for p in active_by_day.get(d, []):
            if min_p < p < max_p and p not in occ:
                student_gaps += 1

    # Faculty workload balance score (0-100, higher = more even daily loads)
    loads = list(fac_day_counts.values())
    if len(loads) > 1:
        mean_l = sum(loads) / len(loads)
        variance = sum((l - mean_l) ** 2 for l in loads) / len(loads)
        balance_score = max(0, min(100, int(round(100 - variance * 15))))
    else:
        balance_score = 100

    total_room_slots = max(1, len(rooms) * len(active_slots))
    room_util_pct = round((len(entries) / total_room_slots) * 100, 1)

    return {
        "solveTimeMs": solve_ms,
        "objectiveValue": objective_val,
        "preferredSlotsUsed": preferred_used,
        "totalSessions": total_sessions,
        "totalPeriods": len(entries),
        "studentGaps": student_gaps,
        "facultyWorkloadBalance": balance_score,
        "roomUtilizationPct": room_util_pct,
    }


def _build_and_solve(
    data: Dict[str, Any],
    excluded_solutions: Optional[List[Set[Tuple[int, str, int, int]]]] = None,
    min_diff_fraction: float = 0.15,
) -> Dict[str, Any]:
    start_ts = time.time()
    pre_reasons = pre_validate(data)
    if pre_reasons:
        return {
            "status": "INFEASIBLE",
            "entries": [],
            "reasons": pre_reasons,
            "metrics": {
                "solveTimeMs": int((time.time() - start_ts) * 1000),
                "objectiveValue": 0,
                "preferredSlotsUsed": 0,
                "totalSessions": 0,
                "totalPeriods": 0,
                "studentGaps": 0,
                "facultyWorkloadBalance": 0,
                "roomUtilizationPct": 0,
            },
        }

    sections = {s["id"]: s for s in data["sections"]}
    subjects = {s["id"]: s for s in data["subjects"]}
    faculty_map = {f["id"]: f for f in data["faculty"]}
    rooms = data["rooms"]
    time_slots = data["timeSlots"]
    assignments = data["assignments"]
    options = data.get("options", {})

    time_limit = float(options.get("timeLimitSeconds", 15))
    respect_prefs = bool(options.get("respectFacultyPreferences", True))
    spread_subjects = bool(options.get("spreadSubjects", True))
    balance_load = bool(options.get("balanceFacultyLoad", True))
    locked_entries = options.get("lockedEntries", [])
    previous_entries = options.get("previousEntries", [])

    active_slots = sorted(
        [
            (ts["day"], int(ts["periodNumber"]))
            for ts in time_slots
            if not ts.get("isBreak", False) and not ts.get("isHoliday", False)
        ],
        key=lambda x: (x[0], x[1]),
    )
    active_set = set(active_slots)
    days = sorted({d for d, _ in active_slots})

    fac_avail = {
        (a["facultyId"], a["day"], int(a["periodNumber"])): a["status"]
        for a in data.get("facultyAvailability", [])
    }
    room_avail = {
        (a["roomId"], a["day"], int(a["periodNumber"])): bool(a["isAvailable"])
        for a in data.get("roomAvailability", [])
    }

    # Build individual schedulable sessions
    sessions: List[Dict[str, Any]] = []
    for asgn in assignments:
        subj = subjects[asgn["subjectId"]]
        ppw = int(subj["periodsPerWeek"])
        block = max(1, int(subj.get("blockSize", 1)))
        if block > 1 and ppw >= block:
            num_blocks = ppw // block
            rem = ppw % block
            for _ in range(num_blocks):
                sessions.append({
                    "assignmentId": asgn["id"],
                    "sectionId": asgn["sectionId"],
                    "subjectId": asgn["subjectId"],
                    "facultyId": asgn["facultyId"],
                    "blockSize": block,
                })
            for _ in range(rem):
                sessions.append({
                    "assignmentId": asgn["id"],
                    "sectionId": asgn["sectionId"],
                    "subjectId": asgn["subjectId"],
                    "facultyId": asgn["facultyId"],
                    "blockSize": 1,
                })
        else:
            for _ in range(ppw):
                sessions.append({
                    "assignmentId": asgn["id"],
                    "sectionId": asgn["sectionId"],
                    "subjectId": asgn["subjectId"],
                    "facultyId": asgn["facultyId"],
                    "blockSize": 1,
                })

    # Map locked entries by (sectionId, subjectId, facultyId) -> queue of (day, period, roomId)
    locked_by_key: Dict[Tuple[int, int, int], List[Tuple[str, int, int]]] = defaultdict(list)
    for le in locked_entries:
        locked_by_key[(le["sectionId"], le["subjectId"], le["facultyId"])].append(
            (le["day"], int(le["periodNumber"]), int(le["roomId"]))
        )

    prev_slots_by_key: Dict[Tuple[int, int, int], Set[Tuple[str, int, int]]] = defaultdict(set)
    for pe in previous_entries:
        prev_slots_by_key[(pe["sectionId"], pe["subjectId"], pe["facultyId"])].add(
            (pe["day"], int(pe["periodNumber"]), int(pe["roomId"]))
        )

    model = cp_model.CpModel()
    x: Dict[Tuple[int, str, int, int], cp_model.IntVar] = {}
    session_vars: Dict[int, List[Tuple[str, int, int, cp_model.IntVar]]] = defaultdict(list)

    sec_cover: Dict[Tuple[int, str, int], List[cp_model.IntVar]] = defaultdict(list)
    fac_cover: Dict[Tuple[int, str, int], List[cp_model.IntVar]] = defaultdict(list)
    room_cover: Dict[Tuple[int, str, int], List[cp_model.IntVar]] = defaultdict(list)
    subj_day_vars: Dict[Tuple[int, int, str], List[cp_model.IntVar]] = defaultdict(list)

    for s_idx, sess in enumerate(sessions):
        sec = sections[sess["sectionId"]]
        subj = subjects[sess["subjectId"]]
        fac = faculty_map[sess["facultyId"]]
        block = sess["blockSize"]

        compat_rooms = [
            r
            for r in rooms
            if r["type"] == subj["requiredRoomType"] and int(r["capacity"]) >= int(sec["strength"])
        ]

        # Check if this session is pinned by a locked entry (only for block=1 or matching start)
        lock_target: Optional[Tuple[str, int, int]] = None
        key = (sess["sectionId"], sess["subjectId"], sess["facultyId"])
        if block == 1 and locked_by_key.get(key):
            lock_target = locked_by_key[key].pop(0)

        for d, p in active_slots:
            if not all((d, p + offset) in active_set for offset in range(block)):
                continue
            if any(
                fac_avail.get((fac["id"], d, p + offset), "AVAILABLE") == "UNAVAILABLE"
                for offset in range(block)
            ):
                continue

            for r in compat_rooms:
                if not all(room_avail.get((r["id"], d, p + offset), True) for offset in range(block)):
                    continue

                if lock_target and (d, p, r["id"]) != lock_target:
                    continue

                var = model.NewBoolVar(f"x_{s_idx}_{d}_{p}_{r['id']}")
                x[(s_idx, d, p, r["id"])] = var
                session_vars[s_idx].append((d, p, r["id"], var))
                subj_day_vars[(sec["id"], subj["id"], d)].append(var)

                for offset in range(block):
                    cp = p + offset
                    sec_cover[(sec["id"], d, cp)].append(var)
                    fac_cover[(fac["id"], d, cp)].append(var)
                    room_cover[(r["id"], d, cp)].append(var)

        if not session_vars[s_idx]:
            return {
                "status": "INFEASIBLE",
                "entries": [],
                "reasons": [
                    f"No valid (time slot, room) combination exists for {sec['name']} - {subj['code']} taught by {fac['name']}."
                ],
                "metrics": {
                    "solveTimeMs": int((time.time() - start_ts) * 1000),
                    "objectiveValue": 0,
                    "preferredSlotsUsed": 0,
                    "totalSessions": len(sessions),
                    "totalPeriods": sum(s["blockSize"] for s in sessions),
                },
            }

        model.AddExactlyOne([v for _, _, _, v in session_vars[s_idx]])

    for vars_list in sec_cover.values():
        if len(vars_list) > 1:
            model.AddAtMostOne(vars_list)

    for vars_list in fac_cover.values():
        if len(vars_list) > 1:
            model.AddAtMostOne(vars_list)

    for vars_list in room_cover.values():
        if len(vars_list) > 1:
            model.AddAtMostOne(vars_list)

    for fac_id, fac in faculty_map.items():
        max_day = int(fac.get("maxPeriodsPerDay", 4))
        max_week = int(fac.get("maxPeriodsPerWeek", 18))
        week_vars = []
        for d in days:
            day_vars = []
            for d2, p2 in active_slots:
                if d2 == d:
                    day_vars.extend(fac_cover.get((fac_id, d, p2), []))
            if day_vars:
                model.Add(sum(day_vars) <= max_day)
                week_vars.extend(day_vars)
        if week_vars:
            model.Add(sum(week_vars) <= max_week)

    # Solution-exclusion cuts for generating genuinely distinct alternatives
    if excluded_solutions:
        max_overlap = max(0, int(len(sessions) * (1.0 - min_diff_fraction)))
        for prev_sol in excluded_solutions:
            overlap_vars = [x[k] for k in prev_sol if k in x]
            if overlap_vars:
                model.Add(sum(overlap_vars) <= min(len(overlap_vars) - 1, max_overlap))

    # Soft constraints objective (maximize)
    objective_terms = []

    if respect_prefs:
        for (s_idx, d, p, _r_id), var in x.items():
            fac_id = sessions[s_idx]["facultyId"]
            block = sessions[s_idx]["blockSize"]
            pref_count = sum(
                1
                for offset in range(block)
                if fac_avail.get((fac_id, d, p + offset)) == "PREFERRED"
            )
            if pref_count > 0:
                objective_terms.append(pref_count * 12 * var)

    # Preserve unlocked entries from previous schedule during Smart Rescheduling
    if previous_entries:
        for (s_idx, d, p, r_id), var in x.items():
            sess = sessions[s_idx]
            key = (sess["sectionId"], sess["subjectId"], sess["facultyId"])
            if (d, p, r_id) in prev_slots_by_key.get(key, set()):
                objective_terms.append(8 * var)

    if spread_subjects:
        for (sec_id, subj_id, d), vars_list in subj_day_vars.items():
            if len(vars_list) > 1:
                excess = model.NewIntVar(0, len(vars_list), f"spread_{sec_id}_{subj_id}_{d}")
                model.Add(excess >= sum(vars_list) - 1)
                objective_terms.append(-10 * excess)

    if balance_load:
        for fac_id in faculty_map:
            daily_loads = []
            for d in days:
                day_vars = []
                for d2, p2 in active_slots:
                    if d2 == d:
                        day_vars.extend(fac_cover.get((fac_id, d, p2), []))
                if day_vars:
                    load_var = model.NewIntVar(0, 10, f"load_{fac_id}_{d}")
                    model.Add(load_var == sum(day_vars))
                    daily_loads.append(load_var)
            if len(daily_loads) > 1:
                max_load = model.NewIntVar(0, 10, f"max_load_{fac_id}")
                model.AddMaxEquality(max_load, daily_loads)
                objective_terms.append(-4 * max_load)

    if objective_terms:
        model.Maximize(sum(objective_terms))

    solver = cp_model.CpSolver()
    solver.parameters.max_time_in_seconds = max(2.0, min(60.0, time_limit))
    solver.parameters.num_search_workers = 4

    status_code = solver.Solve(model)
    elapsed_ms = int((time.time() - start_ts) * 1000)

    if status_code not in (cp_model.OPTIMAL, cp_model.FEASIBLE):
        status_label = "TIMEOUT" if status_code == cp_model.UNKNOWN else "INFEASIBLE"
        reasons = (
            ["Solver reached the time limit before finding a valid schedule. Try increasing the time limit or relaxing availability."]
            if status_label == "TIMEOUT"
            else ["No conflict-free timetable satisfies all hard constraints simultaneously. Check faculty availability, lab capacity, and daily limits."]
        )
        return {
            "status": status_label,
            "entries": [],
            "reasons": reasons,
            "metrics": {
                "solveTimeMs": elapsed_ms,
                "objectiveValue": 0,
                "preferredSlotsUsed": 0,
                "totalSessions": len(sessions),
                "totalPeriods": sum(s["blockSize"] for s in sessions),
            },
        }

    entries = []
    chosen_keys: Set[Tuple[int, str, int, int]] = set()
    for s_idx, sess in enumerate(sessions):
        for d, p, r_id, var in session_vars[s_idx]:
            if solver.Value(var) == 1:
                chosen_keys.add((s_idx, d, p, r_id))
                block = sess["blockSize"]
                for offset in range(block):
                    entries.append({
                        "sectionId": sess["sectionId"],
                        "subjectId": sess["subjectId"],
                        "facultyId": sess["facultyId"],
                        "roomId": r_id,
                        "day": d,
                        "periodNumber": p + offset,
                    })
                break

    obj_val = int(solver.ObjectiveValue()) if objective_terms else 0
    metrics = compute_schedule_metrics(
        entries, active_slots, rooms, faculty_map, fac_avail, elapsed_ms, obj_val, len(sessions)
    )

    return {
        "status": "OPTIMAL" if status_code == cp_model.OPTIMAL else "FEASIBLE",
        "entries": entries,
        "reasons": [],
        "metrics": metrics,
        "_chosen_keys": chosen_keys,
    }


def solve_timetable(data: Dict[str, Any]) -> Dict[str, Any]:
    res = _build_and_solve(data)
    res.pop("_chosen_keys", None)
    return res


def solve_multiple(data: Dict[str, Any], count: int = 3) -> Dict[str, Any]:
    options_list: List[Dict[str, Any]] = []
    excluded: List[Set[Tuple[int, str, int, int]]] = []
    reasons: List[str] = []

    for idx in range(max(1, min(3, count))):
        res = _build_and_solve(data, excluded_solutions=excluded if excluded else None, min_diff_fraction=0.18)
        chosen = res.pop("_chosen_keys", None)
        if res["status"] not in ("OPTIMAL", "FEASIBLE"):
            if idx == 0:
                reasons = res.get("reasons", [])
            else:
                reasons.append(
                    f"Only {len(options_list)} genuinely distinct feasible alternative(s) could be found under current constraints."
                )
            break
        if chosen:
            excluded.append(chosen)
        options_list.append({
            "optionIndex": idx + 1,
            "status": res["status"],
            "entries": res["entries"],
            "metrics": res["metrics"],
        })

    return {
        "status": "OK" if options_list else "INFEASIBLE",
        "options": options_list,
        "reasons": reasons,
    }


def main():
    raw = sys.stdin.read()
    if not raw.strip():
        print(json.dumps({"status": "ERROR", "entries": [], "reasons": ["Empty input payload."], "metrics": {}}))
        sys.exit(1)
    data = json.loads(raw)
    mode = data.get("mode", "single")
    if mode == "multiple":
        count = int(data.get("numAlternatives", 3))
        result = solve_multiple(data, count=count)
    else:
        result = solve_timetable(data)
    print(json.dumps(result))


if __name__ == "__main__":
    main()
