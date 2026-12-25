"""An ego who has lived under one version, read back under another.

    python lived_ego.py live  <file>      # in the older version: she lives two days and a night, and <file> keeps all she has
    python lived_ego.py check <file>      # in the newer one, on the same home: it is all still there, and she goes on

upgrade-docker.sh runs the two in the images of the two releases. She, her person and her keys are
made up, and her mind is a server that gives scripted answers, so nothing leaves the machine.

It uses the functions of the version it runs in: when one it calls is renamed, change the call here.
When a release gives her something new to keep, add it to `live` and to `kept`, so that the next
release is held to it.
"""

import io
import json
import sys
import zipfile
from datetime import timedelta
from pathlib import Path

from application.business.brain import decide
from application.business.data import ChannelType, ProviderType
from application.business.ego import conversation, execute, get_list, sleep
from application.core import contacts, contexts, conversations, destinies, diaries, follows, gallery, histories, identities, keys, long_memories, meanings, paths, realities, spendings, system
from application.core.data import Channel, Entry, Identity, Media, Message, Model, Prompt, Provider
from application.platform import OS, datetimes, objects, ollama

OS._secret_cache_only = True  # her recovery phrase stays out of the machine's keyring
ID = "11111111-2222-3333-4444-555555555555"
PHRASE = "abandon ability able about above absent absorb abstract"
MEMORIES = {
    "person": "Sam is a gardener — نام: سام", "traits": "Sam is direct.", "manner": "Short answers.",
    "wishes": "A greenhouse.", "struggles": "Back pain.", "permissions": "May email the seed shop.",
}


def plain(value):
    if isinstance(value, (list, tuple)):
        return [plain(one) for one in value]
    return json.loads(json.dumps(objects.json(value) if hasattr(value, "__dataclass_fields__") else value, default=str))


def kept(ego):
    now = datetimes.now()
    since, until = now - timedelta(days=400), now + timedelta(days=400)
    return {
        "her identity, faculties and channels": plain(ego),
        "her person": plain(contacts.person(ego)),
        "who else she knows": plain(contacts.others(ego)),
        "what she follows": plain(follows.read_file(ego)),
        "what she spent today": plain(spendings.read_file(ego)),
        **{f"what she keeps as {name}": getattr(long_memories, name)(ego) for name in MEMORIES},
        "her context": plain(contexts.prompt(ego)),
        "her instructions": plain(meanings.custom(ego)),
        "an instruction as it was before she changed it": plain(histories.meanings(ego, since, until)),
        "her reminders": plain(destinies.events(ego, since, until)),
        "her conversation": plain(conversations.read_file(ego)),
        "her earlier day": plain(histories.conversations(ego, since, until)),
        "what she found interesting": plain(histories.interesting(ego, 365)),
        "her reality": plain(realities.read_file(ego)),
        "what waits for her": plain(realities.waiting(ego)),
        "her gallery": plain(gallery.read_file(ego)),
        "her keys": keys.accounts(ego, "email"),
        "her diary": diaries.find(ego),
    }


def missing(was, now, where=""):
    # What a newer version adds is fine; what was there must still be there.
    if isinstance(was, dict) and isinstance(now, dict):
        return [gone for key, value in was.items() for gone in (missing(value, now[key], f"{where}.{key}") if key in now else [f"{where}.{key} is gone"])]
    if isinstance(was, list) and isinstance(now, list) and len(was) <= len(now):
        return [gone for at, value in enumerate(was) for gone in missing(value, now[at], f"{where}[{at}]")]
    return [] if was == now else [f"{where}: {was!r} became {now!r}"]


def with_mind(act, *answers):
    asked, outcome = [], []

    def run(url):
        ego = identities.read(ID)
        ego.thinking = Model(name="qwen3:8b", provider=Provider(type=ProviderType.Local, name="ollama", url=url))
        identities.save(ego)
        outcome.append(act())

    ollama.assert_call(
        run=run,
        validate=lambda sent: asked.append(json.dumps(sent, ensure_ascii=False, default=str)),
        responses=[[{"message": {"content": json.dumps(answer)}, "done": True}] for answer in answers],
    )
    return outcome[0], "".join(asked)


def say(ego, text, hers=False, media=()):
    conversations.append(ego, Entry(contact=None if hers else contacts.person(ego), content=text, channel=ChannelType.Telegram, media=list(media)))


def arrived(text):
    return Message(source={"channel": "telegram"}, prompts=[Prompt(role="user", content=f"SYSTEM\nThe person wrote on telegram: {text}")])


def live(file):
    def cloud(name, model):
        return Model(name=model, provider=Provider(type=ProviderType.Cloud, name=name, url="http://127.0.0.1:9"), api_key="made-up")

    ego = Identity(
        id=ID, name="Elder", birthday="2026-07-01", sleep_time="23:30",
        thinking=Model(name="qwen3:8b", provider=Provider(type=ProviderType.Local, name="ollama", url="http://127.0.0.1:9")),
        system_one=cloud("openai", "gpt-5-mini"), vision=cloud("anthropic", "claude-opus-5-6"), document=cloud("gemini", "gemini-3-pro"),
        stt=cloud("openai", "whisper-1"), tts=cloud("openai", "tts-1"), image_generation=cloud("openai", "gpt-image-1"), video=cloud("gemini", "gemini-3-pro"),
        daily_tokens=5_000_000,
        channels=[Channel(type=ChannelType.Telegram, credentials={"token": "made-up", "username": "elder_bot"}), Channel(type=ChannelType.Discord, credentials={"token": "made-up", "id": "77"})],
    )
    identities.save(ego)
    system.save_recovery_phrase(ego, PHRASE)
    for area in (meanings, destinies, histories):
        area.create_directory(ego)
    for area in (contacts, realities):
        area.create_file(ego)
    conversations.create_file_if_missing(ego)
    workspace = paths.workspace(ID)
    workspace.mkdir(parents=True, exist_ok=True)

    # The first day is yesterday.
    today = datetimes.now
    datetimes.now = lambda: today() - timedelta(days=1)
    contacts.person_address(ego, ChannelType.Telegram, "@sam")
    contacts.find(ego, ChannelType.Telegram, "4242", "sam")
    ida = contacts.save(ego, "Ida", True)
    contacts.join(ego, ida.codes[0], ChannelType.Telegram, "77", "ida")
    follows.save(ego, str(workspace), "Sam puts seed lists here")
    for name, text in MEMORIES.items():
        getattr(long_memories, f"save_{name}")(ego, text)
    watering = meanings.create(ego, "watering plan", "Look at the weather, then `write` the plan.", ["write", "filesystem.read"], "Sam said so.")
    meanings.revise(ego, watering, "watering plan", "Look at the weather twice, then `write` the plan.", ["write", "filesystem.read"], "Sam said so.")
    soon = today() + timedelta(hours=5)
    destinies.save_entry(ego, "reminder", soon.strftime("%Y-%m-%d %H:%M"), "Water the tomatoes")
    destinies.save_entry(ego, "schedule", (soon + timedelta(days=30)).strftime("%Y-%m-%d %H:%M"), "recurrence: weekly\n\nOrder seeds")
    keys.save(ego, "email", "elder@example.org", {"password": "made-up", "host": "imap.example.org"})
    (workspace / "plan.png").write_bytes(b"\x89PNG\r\n\x1a\n")
    picture = gallery.copy_media(ego, str(workspace / "plan.png"))
    gallery.save(ego, [Media(source=picture, caption="the bed plan", question="What is it?", answer="Six beds.")])
    say(ego, "Hi Elder, here is my plan", media=[Media(source=picture, caption="the bed plan")])
    say(ego, "I see six beds.", hers=True)
    realities.append(ego, [arrived("here is my plan")])

    outcome, _ = with_mind(
        lambda: sleep(ID),
        {"keep": {}},
        {"consolidate": {"context": "Sam plans six beds.", "person": "Sam is a gardener — نام: سام\nSam plans six beds.", "interesting": ["Sam draws plans by hand"]}},
    )
    if not outcome.success:
        sys.exit(f"- FAIL: she did not sleep her first night: {outcome.message}")

    # The second day is left in the middle of it.
    datetimes.now = today
    (workspace / "beds.md").write_text("six beds")
    say(ego, "Good morning")
    say(ego, "Morning, Sam.", hers=True)
    execute(ID, "filesystem.read", {"path": "beds.md"})
    realities.append(ego, [arrived("Good morning")])
    realities.wait(ego, [arrived("and the greenhouse?")])
    spendings.add(ego, 1234)

    was = kept(identities.read(ID))
    empty = [what for what, value in was.items() if not value]
    if empty:
        sys.exit(f"- FAIL: she lived, and this is empty: {', '.join(empty)}")
    file.write_text(json.dumps(was, ensure_ascii=False, indent=1), encoding="utf-8")
    print("- pass: an ego lived two days and a night")


def check(file):
    failed = []

    def tell(what, holds, more=""):
        print(f"- {'pass' if holds else 'FAIL'}: {what}" + ("" if holds else f"; {str(more)[:600]}"))
        if not holds:
            failed.append(what)

    was = json.loads(file.read_text(encoding="utf-8"))
    ego = identities.read(ID)
    system.save_recovery_phrase(ego, PHRASE)
    now = plain(kept(ego))
    for what, value in was.items():
        gone = missing(value, now.get(what))
        tell(f"{what}: as it was", not gone, gone)

    listed = get_list()
    tell("she is listed", listed.success and ID in [one.id for one in listed.data[0]], listed)
    diary = zipfile.ZipFile(io.BytesIO(diaries.decrypt(was["her diary"], PHRASE)))
    tell("the diary she wrote before opens", "person.md" in diary.namelist(), diary.namelist())

    outcome, asked = with_mind(lambda: decide(ID, "Sam wants a watering plan", "watering plan", "watering plan", []), {"write": {"text": "Hi!"}})
    tell("she thinks", outcome.success, outcome)
    knows = ("Sam plans six beds", "نام: سام", "Short answers", "Look at the weather twice", "Water the tomatoes", "Good morning", "Sam draws plans by hand")
    tell("with what she knows in front of her", all(part in asked for part in knows), [part for part in knows if part not in asked])
    acted = execute(ID, "filesystem.read", {"path": "beds.md"})
    tell("she acts", acted.success and acted.data[0].result == "six beds", acted)
    shown = conversation(ID)
    tell("the panel gets her conversation", shown.success and "Good morning" in str(shown.data), shown)

    ego = identities.read(ID)
    growing = [{"keep": {}}] if meanings.touched_since(ego, diaries.last_written(ego)) else []
    outcome, _ = with_mind(lambda: sleep(ID), *growing, {"consolidate": {"context": "", "person": "Sam, one night later."}})
    tell("she sleeps a night", outcome.success, outcome)
    ego = identities.read(ID)
    tell("and keeps her day and what it taught her", long_memories.person(ego) == "Sam, one night later.\n" and conversations.read_file(ego) == [] and len(list(histories.md_files(ego))) >= 2, histories.md_files(ego))
    sys.exit(1 if failed else 0)


{"live": live, "check": check}[sys.argv[1]](Path(sys.argv[2]))
