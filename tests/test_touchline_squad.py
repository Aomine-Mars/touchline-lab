"""Synthetic regression tests; no live game, accounts or network."""
import json
import unittest
from itertools import product
from analytics.touchline import availability, build_report, coverage, advice_catalog, FORMATIONS
from llm.touchline_brief import select_actions, messages

def player(i, pos=None, **kw):
    return {"unique_id":i,"name":f"P{i}","positions":pos or {"MC":20},"ca":150,
            "condition":95,"sharpness":95,"jadedness":-200,"injury":None,"status":"first team",**kw}

class IntelligenceTests(unittest.TestCase):
    def test_known_injury_overrides_high_condition(self):
        p=player(1, injury={"back_max":7})
        self.assertEqual(availability(p)["availability"],"injured")

    def test_negative_jadedness_not_fatigue(self):
        self.assertEqual(availability(player(1,jadedness=-287))["availability"],"ready")
        self.assertEqual(availability(player(1,jadedness=310))["availability"],"rest")

    def test_threshold_boundaries(self):
        for condition,jaded,sharp,state in [(84.9,0,95,"rest"),(85,300,95,"caution"),
                (90,200,70,"ready"),(95,0,69,"caution"),(95,301,95,"rest")]:
            self.assertEqual(availability(player(1,condition=condition,jadedness=jaded,sharpness=sharp))["availability"],state)

    def test_missing_fitness_is_unknown_not_zero(self):
        for field in ("condition","sharpness","jadedness","injury"):
            p=player(1);del p[field]
            self.assertEqual(availability(p)["availability"],"unknown")
        self.assertEqual(availability(player(1,condition=-1))["availability"],"unknown")

    def test_senior_status_and_duplicate_id(self):
        r=build_report([player(1),player(1),player(2,status="loaned in"),player(3,status="youth team"),
                        player(4,status="loaned out")],"2030-10-30")
        self.assertEqual(len(r["players"]),2)
        self.assertEqual(r["counts"]["ready"],2)

    def test_familiarity_and_replacements(self):
        r=build_report([player(1,{"DM":20},injury={"back_max":7}),player(2,{"DM":14}),
                        player(3,{"DM":15}),player(4,{"DM":20},condition=60),
                        player(5,{"DM":20},condition=None),player(6,{"DM":18},condition=86)],"2030-10-30")
        d=next(x for x in r["depth"] if x["position"]=="DM")
        self.assertEqual({p["unique_id"] for p in d["candidates"]},{1,3,4,5,6})
        self.assertEqual([p["unique_id"] for p in d["matchday_candidates"]],[3,6])
        a=next(x for x in r["alternatives"] if x["unique_id"]==1)
        self.assertEqual([p["unique_id"] for p in a["positions"][0]["candidates"]],[3,6])

    def test_distinct_coverage_prevents_double_count(self):
        r=build_report([player(1,{"GK":20,"DL":20,"DC":20,"DR":20,"DM":20,"AML":20,"AMC":20,"AMR":20,"ST":20})],"2030-10-30")
        self.assertEqual(r["coverage"]["matchday"]["filled"],1)
        self.assertEqual(r["coverage"]["structural"]["filled"],1)

    def test_max_matching_exhaustive_small_graphs(self):
        slots=("DL","DC","DR")
        for edges in product(range(8),repeat=3):
            p=[player(i+1,{pos:20 for j,pos in enumerate(slots) if mask&(1<<j)}) for i,mask in enumerate(edges)]
            # player helper uses default MC for empty dict, so no eligible slot.
            expected=0
            for a in product(range(-1,3),repeat=3):
                chosen=[x for x in a if x>=0]
                if len(chosen)==len(set(chosen)) and all(x<0 or edges[x]&(1<<j) for j,x in enumerate(a)):
                    expected=max(expected,len(chosen))
            self.assertEqual(coverage(p,slots)["filled"],expected)

    def test_structural_not_temporary(self):
        healthy=[player(1,{"GK":20}),player(2,{"GK":20})]
        injured=[player(1,{"GK":20},injury={"back_max":7}),healthy[1]]
        a=build_report(healthy,"2030-10-30"); b=build_report(injured,"2030-10-30")
        self.assertEqual(a["recruitment"],b["recruitment"])
        self.assertFalse(any(p["position"]=="GK" for p in b["recruitment"]))

    def test_loan_dependence(self):
        r=build_report([player(1,{"GK":20}),player(2,{"GK":20},status="loaned in")],"2030-10-30")
        g=next(x for x in r["recruitment"] if x["position"]=="GK")
        self.assertEqual(g["level"],"monitor")

    def test_formations_have_eleven_starters(self):
        for f in FORMATIONS:
            r=build_report([],None,f)
            self.assertEqual(sum(d["starters"] for d in r["depth"]),11)
            self.assertEqual(r["coverage"]["structural"]["required"],22)
        with self.assertRaises(ValueError):build_report([],None,"invalid")

    def test_ai_cannot_invent_or_omit_injury(self):
        r=build_report([player(1,injury={"back_max":5}),player(2,jadedness=310)],"2030-10-30")
        catalog=advice_catalog(r)
        result,source=select_actions('["recheck"]',catalog)
        self.assertEqual(source,"local_ai")
        self.assertEqual(result[0]["id"],"injuries")
        self.assertIn("P1",result[0]["detail"])
        for raw in ('["fabricated"]','["recheck","recheck"]','No injuries','{}','[]'):
            actions,source=select_actions(raw,catalog)
            self.assertEqual(source,"rule_based")
            self.assertEqual(actions[0]["id"],"injuries")

    def test_ai_context_contains_only_catalog(self):
        r=build_report([player(1)],"2030-10-30")
        payload=json.loads(messages(r,advice_catalog(r))[1]["content"])
        self.assertNotIn("players",payload)
        self.assertIn("actions",payload)

if __name__=="__main__":unittest.main()
