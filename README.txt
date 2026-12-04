FAMILY TREE BUILDER — SETUP

1. Install Python 3.10 or newer.

2. Extract this ZIP, then open the extracted folder in VS Code.

3. Open the VS Code terminal (Terminal > New Terminal) and run:

   python -m venv .venv
   .venv\\Scripts\\Activate.ps1
   pip install -r requirements.txt

   If PowerShell blocks activation, run this once in that terminal:
   Set-ExecutionPolicy -Scope Process -ExecutionPolicy Bypass
   .venv\\Scripts\\Activate.ps1

4. Install the Graphviz desktop application:
   - Windows: download and install Graphviz from https://graphviz.org/download/
   - During installation, allow it to add Graphviz to PATH if offered.
   - Close and reopen VS Code after installing it.
   - Check with: dot -V

   The Python graphviz package and the Graphviz desktop application are separate.
   Both are needed for the family-tree chart PDF.

5. Start the app:

   streamlit run app.py

   Streamlit will open the app in your browser, usually at:
   http://localhost:8501

HOW TO USE

- Add the first person using “Start a new branch”.
- Add another person and choose their relationship to someone already entered:
  - Parent of: the new person is the parent of the selected existing person.
  - Child of: the new person is the child of the selected existing person.
  - Spouse of: the new person is married to the selected existing person.
- Add the second parent with another “Parent of” connection, or use
  “Connect two people already in the list” to connect existing people.
- Download the family_tree.pdf and family_members_list.pdf using the buttons.

IMPORTANT NOTES

- Data is held in Streamlit session memory. It is not permanently saved. If you
  refresh/close the app or the session expires, the entries may be lost.
- The current version does not include import/export of a saved family database.
  Download the PDFs before ending the session.
- A spouse link is shown as a dashed line in the tree chart. Parent-child links
  are shown as solid arrows.
- The indented list lists each person once, by generation, and includes their
  parents, spouse(s), children, and optional notes.
