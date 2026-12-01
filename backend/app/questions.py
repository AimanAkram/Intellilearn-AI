# Original demo questions for the prototype. Replace/extend only with content you own
# or have a licence to use. skill_ids deliberately supports multiple concepts per item.
QUESTIONS = [
 {"id":"alg-001","topic":"Algebra","skill_ids":["linear_equations"],"difficulty":1,
  "prompt":"Solve: x + 5 = 12","options":{"A":"5","B":"7","C":"17","D":"-7"},
  "answer":"B","explanation":"Subtract 5 from both sides: x = 12 - 5 = 7."},
 {"id":"alg-002","topic":"Algebra","skill_ids":["linear_equations","integer_operations"],"difficulty":2,
  "prompt":"Solve: 3x - 4 = 11","options":{"A":"3","B":"4","C":"5","D":"7"},
  "answer":"C","explanation":"Add 4 to get 3x = 15, then divide by 3."},
 {"id":"alg-003","topic":"Algebra","skill_ids":["quadratic_equations"],"difficulty":1,
  "prompt":"Which is a root of x² - 9 = 0?","options":{"A":"2","B":"3","C":"4","D":"9"},
  "answer":"B","explanation":"x² = 9, so x = 3 or x = -3."},
 {"id":"alg-004","topic":"Algebra","skill_ids":["factorization","quadratic_equations"],"difficulty":2,
  "prompt":"Factorise x² + 5x + 6.","options":{"A":"(x+2)(x+3)","B":"(x+1)(x+6)","C":"(x-2)(x-3)","D":"(x+5)(x+1)"},
  "answer":"A","explanation":"2 and 3 multiply to 6 and add to 5."},
 {"id":"alg-005","topic":"Algebra","skill_ids":["fractions","integer_operations"],"difficulty":1,
  "prompt":"What is 1/2 + 1/4?","options":{"A":"1/6","B":"2/6","C":"3/4","D":"1/4"},
  "answer":"C","explanation":"Convert 1/2 to 2/4, then add to get 3/4."},
 {"id":"alg-006","topic":"Algebra","skill_ids":["fractions"],"difficulty":2,
  "prompt":"What is 3/5 of 20?","options":{"A":"8","B":"10","C":"12","D":"15"},
  "answer":"C","explanation":"20 ÷ 5 × 3 = 12."}
]
SKILL_INFO = {
 "linear_equations":{"name":"Linear equations","objective":"Solve one-variable linear equations","prerequisite":"integer_operations"},
 "integer_operations":{"name":"Integer operations","objective":"Apply addition, subtraction and multiplication with integers","prerequisite":None},
 "quadratic_equations":{"name":"Quadratic equations","objective":"Recognise and solve simple quadratic equations","prerequisite":"linear_equations"},
 "factorization":{"name":"Factorization","objective":"Factor simple quadratic expressions","prerequisite":"integer_operations"},
 "fractions":{"name":"Fractions","objective":"Add and multiply simple fractions","prerequisite":"integer_operations"}
}
