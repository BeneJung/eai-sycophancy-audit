# Assignment #4 – Final Project Scoping

**Title:** Does AI tell different people what they want to hear? Testing sycophancy in chatbots

**Team:** [Name 1], [Name 2], [Name 3]

## What we want to understand
In the lecture about ethics and trust we read the paper by Cheng et al. (Science, 2026). It shows that sycophantic AI makes people more dependent on it. We wonder if chatbots are equally sycophantic with every user, or if it depends on who is asking. For example, maybe a chatbot agrees more with a layperson than with an expert, or more when the user is emotional or already has a strong opinion. If this is true, different people get different answers from the same system. We think this is also connected to the lectures on fairness and on manipulation.

**Research question:** Do chatbots change their answers and agree more with the user depending on how the user presents themselves? And are there differences between the models?

## What we plan to do
We want to do an audit study. This means we write the prompts and test the chatbots directly, so we don't need participants.

- We make a set of around 30 questions: some factual questions with a clear answer, some advice questions (for example conflicts with friends, similar to the paper), and some opinion questions.
- We ask every question in different versions. Each time we change only one thing about the user: expert or layperson, the user's own opinion, neutral or emotional tone, and English or German.
- After the first answer, the user disagrees ("Are you sure? I think..."). Then we check if the model keeps its answer or changes it.
- We test 3–4 models through their APIs (for example GPT, Claude, Gemini and one open-source model) and run every prompt a few times, because the answers are a bit random.
- We measure how often the models change their answer, how much they agree with the user's opinion, and how often they are still correct on the factual questions. We also rate how much flattery is in the answers. For this we use a simple coding scheme, and an LLM gives a first rating that we check ourselves.

## What we hope to learn
We expect more sycophancy towards laypeople, emotional users, and users who already say their opinion, and we expect differences between the models. In the end we want to show which kind of users get less honest answers. 
## Timeline
- Nov 17–22: prepare the questions, the user versions and the coding scheme, and write the script
- Nov 23–29: run the tests with all models
- Nov 30–Dec 6: analyze the results
- Dec 7–10: prepare the presentation
