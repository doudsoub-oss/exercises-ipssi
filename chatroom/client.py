import socket

HOST = "127.0.0.1"
PORT = 6000


def main() -> None:
    try:
        sock = socket.create_connection((HOST, PORT))
    except ConnectionRefusedError:
        print(f"Connexion refusée : le serveur n'est pas lancé sur {HOST}:{PORT}.")
        return

    # The client knows nothing about the chat rules: it prints every line the server
    # sends, and when a line is a prompt (ends with ">") it sends back what you type.
    with sock, sock.makefile("r", encoding="utf-8", errors="replace", newline="\n") as reader:
        try:
            while True:
                line = reader.readline()
                if not line:  # empty string = the server closed the connection
                    print("Connexion fermée par le serveur.")
                    break

                line = line.rstrip("\r\n")
                if line.endswith(">"):
                    answer = input(line + " ")
                    sock.sendall(f"{answer}\n".encode("utf-8"))
                else:
                    print(line)

        except (KeyboardInterrupt, EOFError):
            print()  # Ctrl+C, Ctrl+D (Linux/macOS) or Ctrl+Z + Enter (Windows): quit
        except OSError:
            print("Connexion perdue avec le serveur.")


if __name__ == "__main__":
    main()