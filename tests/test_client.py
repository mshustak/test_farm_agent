from tf_agent.client import TestFarmClient as Client
from tf_agent.config import Settings


class FakePage:
    def __init__(self):
        self.urls = []

    def goto(self, url, **_kwargs):
        self.urls.append(url)

    def wait_for_function(self, *_args, **_kwargs):
        return None


def test_login_prompts_and_uses_headless_browser_without_credentials(monkeypatch, tmp_path):
    monkeypatch.delenv("TF_USERNAME", raising=False)
    monkeypatch.delenv("TF_PASSWORD", raising=False)
    client = Client(Settings(profile_dir=tmp_path))
    client._page = FakePage()
    login_states = iter([True, False])
    monkeypatch.setattr(client, "_is_login_page", lambda: next(login_states))
    launches = []
    credentials = []
    monkeypatch.setattr(client, "_launch", lambda headless: launches.append(headless))
    monkeypatch.setattr(client, "_submit_credentials",
                        lambda user, password: credentials.append((user, password)))
    monkeypatch.setattr(client, "close", lambda: None)
    monkeypatch.setattr("builtins.input", lambda _prompt: "test-user")
    monkeypatch.setattr("tf_agent.client.getpass.getpass", lambda _prompt: "test-password")

    result = client.login()

    assert result == "Logged in; session saved to the browser profile."
    assert launches == [True]
    assert credentials == [("test-user", "test-password")]
    assert client._page.urls == ["http://testfarm-ncy.pdgm.com/", "http://testfarm-ncy.pdgm.com/"]


def test_headed_login_keeps_manual_browser_flow(monkeypatch, tmp_path, capsys):
    monkeypatch.delenv("TF_USERNAME", raising=False)
    monkeypatch.delenv("TF_PASSWORD", raising=False)
    client = Client(Settings(profile_dir=tmp_path, headed=True))
    client._page = FakePage()
    monkeypatch.setattr(client, "_is_login_page", lambda: True)
    launches = []
    monkeypatch.setattr(client, "_launch", lambda headless: launches.append(headless))
    monkeypatch.setattr(client, "close", lambda: None)

    result = client.login()

    assert result == "Login detected; session saved to the browser profile."
    assert launches == [False]
    assert "browser window has opened" in capsys.readouterr().out
