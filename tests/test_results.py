import unittest
from unittest.mock import patch
import json
import live
from frequency import frequency_stats
from rating import historical_rating


def page(numbers=None, bonus='13'):
    row = {'game':'LottoMax30','draw_date':'/Date(1797996599000-0400)/',
           'draw':{'winning_numbers':numbers or ['03','08','09','15','25','31','32'],
                   'bonus_number':bonus}, 'promotional_draws':[{'winning_numbers':[1]*7}]}
    return ('gameData: '+json.dumps([row])).encode()


class Results(unittest.TestCase):
    def test_date_and_correction(self):
        first = live.official_draw(page())
        latest = live.merge(first, first, live.official_draw(page(bonus='14')))
        self.assertEqual(len(latest), 1)
        self.assertEqual(str(latest.draw_date[0].date()), '2026-12-22')
        self.assertEqual(latest.bonus[0], 14)

    def test_bad_results(self):
        for raw in [b'', page([1,2]), page(bonus='03'), page(bonus='53'),
                    page().replace(b'LottoMax30',b'Lotto649')]:
            with self.assertRaises(ValueError):
                live.official_draw(raw)

    @patch('live.download', side_effect=OSError)
    def test_offline(self, download):
        with self.assertLogs(level='ERROR'):
            history, _, confirmed = live.refresh(live.SNAPSHOT)
        self.assertFalse(confirmed)
        self.assertGreater(len(history), 1200)
        stats = frequency_stats(history)
        self.assertEqual(sum(r['count'] for r in stats), 7*len(history))
        score = historical_rating(list(range(1,8)),history.tail(30)[live.NUM_COLS].values.tolist())
        self.assertTrue(0 <= score <= 100)

    def test_backtest_trials(self):
        from engine import backtest
        history = live.parse(live.SNAPSHOT.read_bytes())
        scores = backtest(history, None, trials=11)
        self.assertEqual(scores['Lines tested'].tolist(), [11, 11])

    def test_selections(self):
        from suggestions import generate, compare, book
        from datetime import date
        df = live.parse(live.SNAPSHOT.read_bytes())
        target = date(2026,12,25)
        lines = generate(df, target)
        self.assertEqual([len(line) for line in lines], [7]*4)
        numbers = {n for line in lines for n in line}
        self.assertEqual(len(numbers), 28)
        self.assertTrue(numbers <= set(range(1,53)))
        self.assertEqual(lines, generate(df[df.draw_date.dt.date < target], target))
        row = df[df.draw_date == '2026-12-22'].iloc[0]
        self.assertEqual(compare(book()['2026-12-22']['lines'][0],row), ([8,9],False))
