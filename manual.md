# MAJAN language manual

MAJAN is a small programming language created by Jan Janiszewski and Maciej Zalewski for the course "Formal languages and compilers" at Warsaw University of Technology. This manual describes its syntax, what its instructions do and what their limitations are.

A first program:

```majan
int a, b;

function int sum(int a, int b)
{
    return a + b;
}

a = 3;
b = 2;
write(sum(a, b));
```

```output
5
```

## Program structure

A program should have these parts, in this order:

1. declarations of global variables
2. declarations of functions
3. main code

All code outside functions is the main code. It runs from top to bottom. Every variable and function must be declared before it is used.

Spaces, tabs and new lines between elements are ignored. So are comments, which start with `#` and end with the line.

```majan
# This whole line is a comment.
write(1); # So is the rest of this line.
```

```output
1
```

## Names

A name consists of letters, digits and underscores, and does not start with a digit. Only the letters a–z and A–Z are allowed. Upper and lower case are different: `total` and `Total` are two names.

These keywords cannot be used as names:

`int` `float` `bool` `string` `if` `else` `while` `write` `read` `true` `false` `and` `or` `xor` `length` `function` `return`

## Types and values

| Type | Values | Examples |
|---|---|---|
| `int` | whole numbers from -2147483648 to 2147483647 | `0`, `42`, `-7` |
| `float` | 64-bit floating-point numbers | `0.5`, `-12.0` |
| `bool` | truth values | `true`, `false` |
| `string` | text between double quotes | `"Hello"`, `""` |

- An `int` cannot have leading zeros: `007` is an error.
- A `float` needs digits on both sides of the decimal point: write `1.0`, not `1.` or `.5`.
- A `string` can contain any character except a double quote. There are no escape sequences, so `\n` is just a backslash and the letter n.

An `int` can be used wherever a `float` is expected and is converted automatically. No other conversions exist.

## Variables

A declaration consists of a type and one or more names. A value is assigned with `=`.

```majan
int a;
float b, c, d;
string s;
bool tr;

a = 5;
b = a;
s = "text";
write(b);
write(s);
write(tr);
```

```output
5.000000
text
False
```

Until a value is assigned, a variable is `0`, `0.0`, `false` or an empty string, depending on its type.

Variables declared outside functions are global. Functions declared after them can use them too. There cannot be two global variables with the same name. Variables cannot be declared inside `if` or `while`.

## Operators

From the strongest to the weakest:

| Operators | Meaning | Works on |
|---|---|---|
| `!` `+` `-` before a value | negation, signs | `bool` for `!`, numbers for signs |
| `*` `/` | multiplication, division | numbers |
| `+` `-` | addition, subtraction | numbers; `+` also joins strings |
| `==` `<` `>` `<=` `>=` | comparison | two values of the same type, but not strings |
| `and` | true if both sides are true | `bool` |
| `xor` | true if the sides are different | `bool` |
| `or` | true if at least one side is true | `bool` |

Operators from the same row are evaluated from left to right. Parentheses change the order.

```majan
write(2 + 5 * 3 + 3);
write((2 + 5) * 3);
write(1 + 1 < 3 and !false);
```

```output
20
21
True
```

### Arithmetic

If both numbers are `int`, the result is an `int`. If at least one is a `float`, the result is a `float`.

```majan
write(6 + 0.6);
write(7 / 2);
write(-7 / 2);
write(7 / 2.0);
```

```output
6.600000
3
-3
3.500000
```

- Dividing two `int` values rounds towards zero.
- Dividing an `int` by the `int` zero stops the program with the message `Runtime error: division by zero` and exit code 1.
- `int` results outside the allowed range wrap around: `2147483647 + 1` is `-2147483648`.

### Logic

`and` and `or` evaluate their right side only when the left side does not decide the result. Here, the division by zero never happens:

```majan
int a, b;
a = 1;
write(b == 0 or a / b > 2);
write((a >= 0 and a < 10) xor true);
```

```output
True
False
```

### Strings

`+` joins two strings, and `length(...)` gives the length of a string in bytes. Letters outside the English alphabet usually take more than one byte.

```majan
string name;
name = "Ma" + "jan";
write("Hello, " + name + "!");
write(length(name));
```

```output
Hello, Majan!
5
```

## Instructions

### Expression

Any expression followed by a semicolon is an instruction. This is mostly useful for calling functions, because the result is ignored.

```majan
int x, y;
x + y;
677.4343;
(x >= 0 and x < 10) or y > 3;
```

### If

The condition must be a `bool`. The instructions in the first braces run if it is `true`. The `else` part is optional and runs if it is `false`. The braces are always required.

```majan
int a, b;

if (2 > 4) {
    a = 6;
} else {
    a = 8;
}

if (a > 0) {
    b = a + 1;
}

write(a);
write(b);
```

```output
8
9
```

### While

The instructions in braces repeat as long as the condition is `true`.

```majan
int a;
a = 6;
while (a < 10) {
    write(a);
    a = a + 1;
}
```

```output
6
7
8
9
```

### Read

`read` takes the next value from the input and stores it in a variable. Values are separated by spaces or new lines.

```majan
int age;
string name;
read(name);
read(age);
write(name);
write(age + 1);
```

```input
Ada 36
```

```output
Ada
37
```

- A `string` gets one word, up to 255 bytes long.
- If the input is not a number, an `int` or `float` variable keeps its old value.
- Reading into a `bool` is not supported.

### Write

`write` prints the value of an expression and starts a new line. A `float` is printed with six digits after the decimal point, and a `bool` as `True` or `False`.

```majan
write(12);
write(2.5);
write(1 < 2);
write("text");
```

```output
12
2.500000
True
text
```

## Functions

A function declaration consists of:

1. the keyword `function`
2. the type of the result: `int` or `float`
3. the name
4. parameters in parentheses, each with a type (`int` or `float`) and a name; there can be none
5. the code in braces, which must end with `return` and the result

`return` can only be the last instruction of a function.

```majan
function float sum(int a, float b)
{
    float c;
    c = a + b;
    return c;
}

function int writeSum(int a, float b)
{
    write(sum(a, b));
    return 0;
}

writeSum(1, 2.5);
```

```output
3.500000
```

A function can call itself and the functions declared before it. Functions cannot be declared inside other functions, `if` or `while`.

```majan
function int factorial(int n)
{
    int result;
    result = 1;
    if (n > 1) {
        result = n * factorial(n - 1);
    }
    return result;
}

write(factorial(5));
```

```output
120
```

### Local variables

Parameters and variables declared in a function are local: they exist only inside it. If a local and a global variable have the same name, the function uses the local one.

```majan
int x;

function int change()
{
    int x;
    x = 9;
    return x;
}

x = 1;
write(change());
write(x);
```

```output
9
1
```

If a variable and a function have the same name, the name means the variable, so the function cannot be called there.

## Errors

If a program contains mistakes, the compiler prints each one with its line number and generates no code. After a syntax error, which means the program's structure is wrong, it stops and does not look for further mistakes. For example, `int a; a = 1.5;` gives:

```
ERROR (line 1): Cannot assign float to variable 'a' of type int
```
