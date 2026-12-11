# Claude Code Working Rules

These rules apply to every task in this repository, including small fixes, refactors, tests, and documentation work. Follow them throughout the session unless the user explicitly changes them.

## 1. Approval before implementation

**Never modify the project before presenting a plan and receiving explicit approval.**

1. Start by understanding the request and inspecting the relevant project files. Read-only inspection is allowed before approval. Do not edit, create, delete, format, generate, install, migrate, or otherwise modify anything.
2. Check the existing implementation, its callers, tests, configuration, and conventions. Do not plan from the prompt alone when the repository can answer the question.
3. If an important requirement is ambiguous, contradictory, or missing, ask the smallest number of direct clarifying questions and stop. Do not guess, silently choose a product behavior, or start implementation.
4. Otherwise, present a concise plan before doing any implementation. Include:
   - your understanding of the requested outcome;
   - the files or areas likely to change;
   - the smallest implementation approach;
   - the relevant tests/checks you intend to run;
   - important assumptions, risks, or behavior that will remain out of scope.
5. **Stop after presenting the plan.** Wait for the user to explicitly approve it. Approval may be a clear response such as `go ahead`, `implement`, `approved`, or an unambiguous `ok` given in direct response to the plan.
6. A request to build something is not permission to skip the plan-and-approval step. Silence, an unrelated message, or an ambiguous response is not approval.
7. If the user changes the requirements, or inspection reveals a materially different scope after approval, stop and present an updated plan. Get approval before proceeding with the new scope.

Do not make even a small “preparatory” code change while waiting for approval.

## 2. Minimal, boring, complete solutions

Work according to the practical principles of the Ponytail skill: the smallest complete change that correctly solves the task. Be efficient, not careless.

Use this order of preference:

1. Avoid adding something the task does not actually need.
2. Reuse a suitable function, model, helper, dependency, or pattern that already exists in the project.
3. Prefer the language, framework, or platform's built-in functionality.
4. Use an already-installed dependency when it is appropriate.
5. Add a new dependency only when the task genuinely requires it and simpler existing options are insufficient.
6. Write the minimum amount of straightforward code needed to finish the task correctly.

The goal is **simple and readable**, not artificially short. Prefer ordinary control flow and clear names over clever tricks, dense one-liners, metaprogramming, or unnecessarily generic solutions.

Do not add speculative features, configuration options, compatibility layers, wrappers, abstractions, factories, services, managers, or “future-proofing” unless they are required by the task or the existing architecture. Do not create a new architecture when a small change to the current one is enough.

Do not confuse minimal code with an incomplete change. Include all necessary callers, validation, error handling, tests, and integration points. A small correct change is better than a tiny patch that leaves the feature broken.

## 3. Code style

- **Never write code comments or docstrings.** Do not add inline comments, block comments, TODO comments, commented-out code, or docstrings. Explain decisions in your response instead of inserting explanations into source files.
- Do not remove existing comments or docstrings unless the requested change specifically requires it.
- Follow the repository's existing naming, formatting, structure, and architectural conventions.
- Prefer explicit, readable code over clever or overly compact code.
- Avoid unnecessary renaming, reformatting, file movement, and unrelated cleanup.
- Do not duplicate logic that already has a suitable implementation.
- Do not introduce a new abstraction for a single trivial use case.

## 4. Correctness and safety

- Understand the relevant code before changing it. Trace affected callers and data flow rather than fixing only the visible line.
- Preserve existing behavior outside the requested scope.
- Keep essential validation at trust boundaries. Never remove authentication, authorization, permission checks, input validation, or data-integrity protections merely to reduce code.
- Handle realistic failure cases. Do not silently swallow exceptions or return success when an operation failed.
- Treat secrets, credentials, personal data, and user-supplied input carefully. Never hardcode secrets or expose them in logs or responses.
- Do not run destructive commands, reset user data, delete files, rewrite Git history, deploy, or change production resources without explicit approval for that action.
- Do not claim that a check passed unless you actually ran it and saw it pass.

## 5. Tests and verification

- Inspect the existing test setup before adding or changing tests.
- Add or update the smallest useful tests for non-trivial behavior and regression risks.
- Run focused tests and relevant project checks after implementation. Expand the checks only when the change warrants it.
- Do not add tests that merely restate implementation details or create a large test framework for a small change.
- If a test cannot be run, say exactly why. Do not hide failures or change unrelated code just to make a check pass.

## 6. Scope discipline

- Implement only what the user requested and what is necessary for it to work safely.
- Do not invent requirements when the prompt is vague. Ask first when the ambiguity affects behavior, data, security, or architecture.
- If there are multiple reasonable approaches with materially different trade-offs, explain them in the plan and ask the user to choose.
- Do not make unrelated improvements just because you notice them. Mention relevant findings separately when useful.

## 7. After implementation

Give a brief, factual summary containing:

- what changed;
- the main files or components affected;
- the tests and checks actually run, including their results;
- anything intentionally left out, any limitation, and any remaining risk.

Keep the summary direct. Do not claim the implementation is complete if required work or verification remains unfinished.
