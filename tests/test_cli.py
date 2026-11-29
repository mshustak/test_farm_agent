from tf_agent.cli import parse_args


def test_history_defaults_to_14_days():
    args = parse_args(["history", "EPOSTESTS-1184"])

    assert args.days == 14
