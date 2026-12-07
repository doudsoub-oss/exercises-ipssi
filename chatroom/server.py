import socket
import string
import threading
from datetime import datetime

HOST = "127.0.0.1"
PORT = 6000

# Prompts: every server reply ends with one of these lines (ending with " >")
PSEUDO_PROMPT = "Choisissez un pseudo >"
MENU_PROMPT = "1 : écrire un message   2 : voir la conversation >"
MESSAGE_PROMPT = "Votre message >"

# The single conversation shared by every client thread (in memory only)
conversation: list[str] = []
conversation_lock = threading.Lock()


class ClientGone(ConnectionError):
    """Raised when the client closes its connection."""


def add_to_conversation(line: str) -> None:
    """Append a line to the conversation and show it in the server's terminal."""
    with conversation_lock:
        conversation.append(line)
        print(line)  # inside the lock so the terminal shows lines in the same order


def clean_message(text: str) -> str:
    """Remove surrounding spaces and trailing '>' so no line can look like a prompt."""
    return text.strip().rstrip(string.whitespace + ">")


def send(conn: socket.socket, *lines: str) -> None:
    """Send text lines, each terminated by a newline, encoded in UTF-8."""
    conn.sendall("".join(f"{line}\n" for line in lines).encode("utf-8"))


def ask(conn: socket.socket, reader, *lines: str) -> str:
    """Send lines (the last one is a prompt) and return the line the client answers."""
    send(conn, *lines)
    answer = reader.readline()
    if not answer:  # empty string = the client closed the connection
        raise ClientGone
    return answer.rstrip("\r\n")


def handle_client(conn: socket.socket) -> None:
    """One thread per client: pseudo, then the menu loop until the client leaves."""
    pseudo = None
    # makefile() gives us readline(): TCP is a byte stream, this splits it into lines
    reader = conn.makefile("r", encoding="utf-8", errors="replace", newline="\n")
    try:
        # Pseudo: ask again until it is not empty
        answer = ask(conn, reader, PSEUDO_PROMPT).strip()
        while not answer:
            answer = ask(conn, reader, "Pseudo invalide.", PSEUDO_PROMPT).strip()
        pseudo = answer
        add_to_conversation(f"*** {pseudo} s'est connecté(e)")

        # Menu loop: `reply` holds the lines sent just before the next menu prompt
        reply = [f"Bienvenue {pseudo} !"]
        while True:
            choice = ask(conn, reader, *reply, MENU_PROMPT).strip()

            if choice == "1":
                message = clean_message(ask(conn, reader, MESSAGE_PROMPT))
                if message:
                    received_at = datetime.now().strftime("%H:%M")
                    add_to_conversation(f"[{received_at}] {pseudo} : {message}")
                    reply = ["Message envoyé."]
                else:
                    reply = ["Message vide."]

            elif choice == "2":
                with conversation_lock:
                    lines = conversation.copy()
                reply = ["--- conversation ---", *(lines or ["(vide)"]), "--- fin ---"]

            else:
                reply = ["Choix invalide."]

    except OSError:
        pass  # connection closed, cleanly (ClientGone) or not (reset, broken pipe)
    finally:
        if pseudo:  # only clients who chose a pseudo appear in the conversation
            add_to_conversation(f"*** {pseudo} s'est déconnecté(e)")
        reader.close()
        conn.close()


def main() -> None:
    with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as server:
        # Allow restarting the server immediately without "Address already in use"
        server.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
        server.bind((HOST, PORT))
        server.listen()
        print(f"Serveur en écoute sur {HOST}:{PORT}")

        try:
            while True:
                conn, _ = server.accept()  # blocks until a client connects
                threading.Thread(target=handle_client, args=(conn,), daemon=True).start()
        except KeyboardInterrupt:
            print("\nArrêt du serveur.")


if __name__ == "__main__":
    main()