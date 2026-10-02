from answer_from_docs import answer

question = "What currency is used in Dubai?"
result = answer(question)
print("Question:", question)
print("Answer:", result["answer"])
print("Sources:", result["sources"])

print("-" * 40)

question = "Is it safe to travel to Bangkok right now?"
result = answer(question)
print("Question:", question)
print("Answer:", result["answer"])
print("Sources:", result["sources"])

print("-" * 40)

question = "What should I eat in Mumbai?"
result = answer(question)
print("Question:", question)
print("Answer:", result["answer"])
print("Sources:", result["sources"])
