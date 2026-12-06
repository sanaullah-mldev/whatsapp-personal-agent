import argparse
import os
import time

from agent_controller import WhatsAppAgentController
from ai_brain import AgentBrain
from config import load_config
from memory_store import MemoryStore
from timer_manager import ReplyTimerManager


def load_local_env(env_path: str = ".env") -> None:
    if not os.path.exists(env_path):
        return
    with open(env_path, "r", encoding="utf-8") as f:
        for raw_line in f:
            line = raw_line.strip()
            if not line or line.startswith("#") or "=" not in line:
                continue
            key, val = line.split("=", 1)
            key = key.strip()
            val = val.strip().strip('"').strip("'")
            if key and key not in os.environ:
                os.environ[key] = val


def default_outbound_sender(phone_number: str, channel: str, content: str) -> None:
    print(f"\n[OUTBOUND -> {phone_number} | {channel}]\n{content}\n")


def build_controller() -> WhatsAppAgentController:
    load_local_env(".env")
    cfg = load_config()
    memory = MemoryStore(db_path=cfg.db_path)
    timer_manager = ReplyTimerManager(delay_seconds=cfg.text_reply_delay_seconds)
    brain = AgentBrain(config=cfg)
    return WhatsAppAgentController(
        config=cfg,
        memory=memory,
        timer_manager=timer_manager,
        brain=brain,
        outbound_sender=default_outbound_sender,
    )


def run_simulation() -> None:
    print("=== WhatsApp Personal Agent Simulation Started ===")
    controller = build_controller()

    # 1. New contact calls first time (audio) -> no agent reply yet
    res_1 = controller.handle_missed_call(
        phone_number="+923001112233",
        call_type="audio",
        display_name="Ali",
        caller_note="Asking about project status",
    )
    print("1st Audio Call response:", res_1)

    # 2. Same contact calls second time (video) within 60 mins -> agent responds & logs note
    res_2 = controller.handle_missed_call(
        phone_number="+923001112233",
        call_type="video",
        display_name="Ali",
        caller_note="Urgent quick question on video",
    )
    print("2nd Video Call response:", res_2)

    # 3. Text message arrives, then owner replies within 5 mins -> timer cancelled
    controller.handle_incoming_text(
        phone_number="+923004445566",
        message_text="Bro, please share the notes",
        display_name="Hamza",
    )
    print("Hamza pending timer before reply:", controller.timer_manager.has_pending_timer("+923004445566"))
    cancelled = controller.handle_owner_reply(
        phone_number="+923004445566",
        reply_text="Yes Hamza, I'll send them in a little while.",
    )
    print("Cancelled pending timer on owner reply:", cancelled)

    # 4. Review summary notes when owner checks back
    notes = controller.get_and_clear_summary_notes()
    print(f"\n=== Summary Notes ({len(notes)}) ===")
    for n in notes:
        print(f"- [{n['event_type']}] {n['phone_number']}: {n['note_text']}")

    controller.timer_manager.cancel_all()
    print("\n=== Simulation Completed ===")


def main() -> None:
    parser = argparse.ArgumentParser(description="WhatsApp Personal Agent")
    parser.add_argument(
        "--simulate",
        action="store_true",
        help="Run a local simulation of call attempts, text timer cancellation, and summary notes.",
    )
    args = parser.parse_args()

    if args.simulate:
        run_simulation()
        return

    controller = build_controller()
    print(
        f"{controller.config.agent_name} initialized for {controller.config.owner_name} "
        f"(text delay: {controller.config.text_reply_delay_seconds}s, "
        f"call trigger attempt: {controller.config.call_trigger_attempt}). "
        "Ready for webhook/event integration. Press Ctrl+C to exit."
    )
    try:
        while True:
            time.sleep(10)
    except KeyboardInterrupt:
        controller.timer_manager.cancel_all()
        print("\nAgent stopped cleanly.")


if __name__ == "__main__":
    main()