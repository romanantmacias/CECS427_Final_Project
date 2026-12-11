"""Tests for app.py, using Streamlit's AppTest (runs the page without a browser).

AppTest runs app.py, lets the test change widgets (found by their key=), re-runs it,
and reads back what was displayed. app.metric[2] is the third metric, "Route distance".
Run with:  python -m unittest discover -s tests -v
"""
import unittest
from pathlib import Path
from streamlit.testing.v1 import AppTest

APP = str(Path(__file__).resolve().parents[1]/'app.py')


class AppTests(unittest.TestCase):
    def test_controls_and_results(self):
        # Walks through the demo: default route, detour, no route, reopen, same place.
        # Default trip is Fire Station 22 -> VA Medical Center.
        app=AppTest.from_file(APP).run(timeout=30)
        self.assertEqual(len(app.exception),0)
        self.assertEqual(app.selectbox(key='start').value,'Fire Station 22')
        self.assertEqual(app.selectbox(key='destination').value,'VA Medical Center')
        self.assertEqual(app.metric[2].value,'1.64 mi')
        # Close Bellflower: the route detours and gets longer.
        app.multiselect(key='blocked').set_value(['Bellflower Boulevard']).run(timeout=30)
        self.assertEqual(len(app.exception),0)
        self.assertEqual(app.metric[2].value,'2.23 mi')
        # Close both streets into the VA Medical Center: no route.
        app.multiselect(key='blocked').set_value(['Courage Way','Navy Way']).run(timeout=30)
        self.assertEqual(app.metric[2].value,'No route')
        self.assertTrue(app.error)
        # Reopen everything.
        app.button[0].click().run(timeout=30)
        self.assertEqual(app.metric[2].value,'1.64 mi')
        self.assertEqual(app.multiselect(key='blocked').value,[])
        # Same start and destination.
        app.selectbox(key='destination').set_value('Fire Station 22').run(timeout=30)
        self.assertEqual(app.metric[2].value,'0 mi')
        self.assertEqual(len(app.exception),0)


if __name__=='__main__':
    unittest.main()
