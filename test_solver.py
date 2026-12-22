from solve import solve_multiple, solve_timetable


def base_payload():
    days = ["MON", "TUE", "WED", "THU", "FRI"]
    time_slots = []
    for d in days:
        for p in [1, 2, 3, 4, 5]:
            time_slots.append({
                "day": d,
                "periodNumber": p,
                "isBreak": p == 3,
                "isHoliday": False,
            })
    return {
        "timeSlots": time_slots,
        "sections": [{"id": 1, "name": "CSE-3A", "strength": 60}],
        "subjects": [
            {
                "id": 1,
                "code": "CS301",
                "name": "Data Structures",
                "type": "THEORY",
                "periodsPerWeek": 3,
                "blockSize": 1,
                "requiredRoomType": "CLASSROOM",
            },
            {
                "id": 2,
                "code": "CS301L",
                "name": "DS Lab",
                "type": "PRACTICAL",
                "periodsPerWeek": 2,
                "blockSize": 2,
                "requiredRoomType": "LAB",
            },
        ],
        "faculty": [
            {"id": 1, "name": "Rahul Sharma", "maxPeriodsPerDay": 4, "maxPeriodsPerWeek": 18}
        ],
        "facultyAvailability": [],
        "rooms": [
            {"id": 1, "code": "CR-101", "type": "CLASSROOM", "capacity": 65},
            {"id": 2, "code": "LAB-1", "type": "LAB", "capacity": 65},
        ],
        "roomAvailability": [],
        "assignments": [
            {"id": 1, "sectionId": 1, "subjectId": 1, "facultyId": 1},
            {"id": 2, "sectionId": 1, "subjectId": 2, "facultyId": 1},
        ],
    }


def test_valid_schedule_with_consecutive_lab_no_break_crossing():
    res = solve_timetable(base_payload())
    assert res["status"] in ("OPTIMAL", "FEASIBLE")
    assert len(res["entries"]) == 5
    lab_entries = [e for e in res["entries"] if e["subjectId"] == 2]
    assert len(lab_entries) == 2
    assert lab_entries[0]["day"] == lab_entries[1]["day"]
    assert abs(lab_entries[0]["periodNumber"] - lab_entries[1]["periodNumber"]) == 1
    # Must not schedule on break period 3
    assert all(e["periodNumber"] != 3 for e in res["entries"])
    # Practical must use LAB room (id 2), Theory must use CLASSROOM (id 1)
    assert all(e["roomId"] == 2 for e in lab_entries)
    assert all(e["roomId"] == 1 for e in res["entries"] if e["subjectId"] == 1)


def test_infeasible_faculty_weekly_capacity():
    payload = base_payload()
    payload["faculty"][0]["maxPeriodsPerWeek"] = 2
    res = solve_timetable(payload)
    assert res["status"] == "INFEASIBLE"
    assert len(res["reasons"]) > 0


def test_respects_faculty_unavailable_slots():
    payload = base_payload()
    # Make faculty unavailable on MON..THU all periods so only FRI is open
    for d in ["MON", "TUE", "WED", "THU"]:
        for p in [1, 2, 4, 5]:
            payload["facultyAvailability"].append({
                "facultyId": 1,
                "day": d,
                "periodNumber": p,
                "status": "UNAVAILABLE",
            })
    # 5 periods needed, 4 active periods on FRI -> infeasible
    res = solve_timetable(payload)
    assert res["status"] == "INFEASIBLE"


def test_infeasible_insufficient_room_capacity():
    payload = base_payload()
    payload["rooms"][0]["capacity"] = 30  # section strength is 60
    res = solve_timetable(payload)
    assert res["status"] == "INFEASIBLE"
    assert any("capacity" in r.lower() for r in res["reasons"])


def test_no_clashes_across_two_sections_shared_faculty():
    payload = base_payload()
    payload["sections"].append({"id": 2, "name": "CSE-3B", "strength": 55})
    payload["rooms"].append({"id": 3, "code": "CR-102", "type": "CLASSROOM", "capacity": 65})
    payload["assignments"].append({"id": 3, "sectionId": 2, "subjectId": 1, "facultyId": 1})
    res = solve_timetable(payload)
    assert res["status"] in ("OPTIMAL", "FEASIBLE")
    assert len(res["entries"]) == 8

    # Verify zero faculty clashes and zero room clashes
    fac_slots = [(e["facultyId"], e["day"], e["periodNumber"]) for e in res["entries"]]
    room_slots = [(e["roomId"], e["day"], e["periodNumber"]) for e in res["entries"]]
    sec_slots = [(e["sectionId"], e["day"], e["periodNumber"]) for e in res["entries"]]
    assert len(fac_slots) == len(set(fac_slots))
    assert len(room_slots) == len(set(room_slots))
    assert len(sec_slots) == len(set(sec_slots))


def test_multiple_timetable_generation_produces_distinct_options():
    res = solve_multiple(base_payload(), count=3)
    assert res["status"] == "OK"
    assert len(res["options"]) >= 2
    slot_sets = [
        {(e["sectionId"], e["subjectId"], e["day"], e["periodNumber"]) for e in opt["entries"]}
        for opt in res["options"]
    ]
    assert slot_sets[0] != slot_sets[1]


def test_smart_rescheduling_respects_locked_entries():
    payload = base_payload()
    payload["options"] = {
        "lockedEntries": [
            {"sectionId": 1, "subjectId": 1, "facultyId": 1, "roomId": 1, "day": "THU", "periodNumber": 5}
        ]
    }
    res = solve_timetable(payload)
    assert res["status"] in ("OPTIMAL", "FEASIBLE")
    assert any(
        e["subjectId"] == 1 and e["day"] == "THU" and e["periodNumber"] == 5
        for e in res["entries"]
    )

